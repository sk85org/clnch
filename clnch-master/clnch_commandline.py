import os
import fnmatch

import pyauto

import ckit
from ckit.ckit_const import *

import clnch_misc
import clnch_native
import clnch_ini
import clnch_isearch


## @addtogroup commandline
## @{

#--------------------------------------------------------------------

## コマンドラインからのコマンド実行機能
class commandline_Launcher:

    def __init__( self, main_window ):
        self.main_window = main_window
        self.command_list = []
        self.isearch = clnch_isearch.IncrementalSearch()

    ## 入力された文字列からコマンドを探す
    #
    #  前方一致を優先し、前方一致が無い場合は部分列一致（短縮形）で探します。
    #    例: "g"   → Google（前方一致）
    #        "ggl" → Google（部分列一致）
    #
    #  部分列一致は clnch.ini の [MISC] command_loose_match を 0 にすると無効になります。
    #
    #  @param key  入力されたコマンド名の部分
    #  @return     ( コマンド名, コマンド ) のタプルのリスト
    #
    def findCommand( self, key ):

        key = key.strip().lower()
        if not key:
            return []

        # 前方一致
        matched = []
        for name, command in self.command_list:
            if name.strip().lower().startswith( key ):
                matched.append( ( name, command ) )

        if matched:
            return matched

        # 前方一致が無ければ部分列一致（短縮形）
        if not clnch_ini.getint( "MISC", "command_loose_match", 1 ):
            return []

        for name, command in self.command_list:
            # fnmatch は Windows では大小文字を区別しないが、
            # OS に依存しないようこちらで小文字に揃えておく
            if self.isearch.fnmatch( name.lower(), key, "inaccurate" ):
                matched.append( ( name, command ) )

        return matched

    def onCandidate( self, update_info ):

        basedir = "."

        left = update_info.text[ : update_info.selectionLeft() ]
        pos_arg = left.rfind(";")+1
        arg = left[ pos_arg : ]
        pos_dir = max( arg.rfind("/")+1, arg.rfind("\\")+1 )
        directory = arg[:pos_dir]
        directory_lower = directory.lower()
        name_prefix = arg[pos_dir:].lower()

        dirname_list = []
        filename_list = []
        candidate_list = []
        
        if len(directory)>0:

            try:
                path = ckit.joinPath( basedir, directory )

                drive, tail = os.path.splitdrive(path)
                unc = ( drive.startswith("\\\\") or drive.startswith("//") )

                if unc:
                    clnch_misc.checkNetConnection(path)
                if unc and not tail:
                    servername = drive.replace('/','\\')
                    infolist = clnch_native.enumShare(servername)
                    for info in infolist:
                        if info[1]==0:
                            if info[0].lower().startswith(name_prefix):
                                if ckit.pathSlash():
                                    dirname_list.append( info[0] + "/" )
                                else:
                                    dirname_list.append( info[0] + "\\" )
                else:
                    infolist = clnch_native.findFile( ckit.joinPath(path,'*'), use_cache=True )
                    for info in infolist:
                        if info[0].lower().startswith(name_prefix):
                            if info[3] & ckit.FILE_ATTRIBUTE_DIRECTORY:
                                if ckit.pathSlash():
                                    dirname_list.append( info[0] + "/" )
                                else:
                                    dirname_list.append( info[0] + "\\" )
                            else:                    
                                filename_list.append( info[0] )
            except:
                pass

        # コマンド名の部分だけを対象にする（';' 以降はファイルの補完に任せる）
        if ";" not in left:
            for name, command in self.findCommand( left ):
                candidate_list.append( name )

        return dirname_list + filename_list + candidate_list

    def onEnter( self, commandline, text, mod ):
        
        args = text.split(';')
        
        command_name = args[0].strip().lower()
        
        def found(name, command):
            
            # 引数を取るコマンドを引数なしで実行しようとした場合は、すぐには実行せずに
            # 引数の入力画面を出す。
            # 例: "google" で Enter → タイトルが "Google" の空の入力欄が出て、検索語の入力を待つ
            if len(args)==1 and getattr( command, "needs_argument", False ):
                # ( command, コマンド名, mod, 入力されていた文字列 ) を渡す。
                # 入力されていた文字列は、引数入力画面で Escape したときに戻すために使う。
                self.main_window.pending_argument = ( command, name, mod, args[0].strip() )
                commandline.quit()
                return
            
            info = ckit.CommandInfo()
            info.args = args[1:]
            info.mod = mod

            commandline.planCommand( command, info, text )
            commandline.quit()
        
        # 完全一致を最優先
        for name, command in self.command_list:
            if name.strip().lower() == command_name:
                found(name, command)
                return True

        # 無ければ短縮形で探す。一意に決まるときだけ実行する
        #（複数に当たるときは候補から選ばせる）
        matched = self.findCommand( command_name )
        if len(matched)==1:
            found( *matched[0] )
            return True

        return False
    
    def onStatusString( self, text ):
        return None
    

## コマンドラインでファイルパスを起動する機能
class commandline_ExecuteFile:

    def __init__( self, main_window ):
        self.main_window = main_window

    def onCandidate( self, update_info ):
        return []
    
    def onEnter( self, commandline, text, mod ):
    
        args = text.split(';')
        
        file = args[0]

        if not os.path.exists(file):
            return False
        
        for association in self.main_window.association_list:
            for pattern in association[0].split():
                if fnmatch.fnmatch( file, pattern ):

                    info = ckit.CommandInfo()
                    info.args = args
                    info.mod = mod

                    commandline.planCommand( association[1], info, text )
                    commandline.quit()

                    return True
        
        joint_args = clnch_misc.joinArgs(args[1:])
        
        directory, tmp = ckit.splitPath(file)
    
        if not os.path.isabs(file):
            file = os.path.abspath(file)

        #print( "File: %s" % ( file, ) )
        #print( "      %s" % ( joint_args, ) )

        def jobShellExecute( job_item ):
            pyauto.shellExecute( None, file, joint_args, directory )

        def jobShellExecuteFinished( job_item ):
            pass

        job_item = ckit.JobItem( jobShellExecute, jobShellExecuteFinished )
        ckit.JobQueue.defaultQueue().enqueue(job_item)

        commandline.appendHistory( text )
        
        commandline.quit()

        return True

    def onStatusString( self, text ):
        return None


## コマンドラインで URL を起動する機能
class commandline_ExecuteURL:

    def __init__( self, main_window ):
        self.main_window = main_window

    def onCandidate( self, update_info ):
        return []
    
    def onEnter( self, commandline, text, mod ):
    
        if not (text.lower().startswith("http:") or text.lower().startswith("https:")):
            return False    
        
        #print( "URL: %s" % ( text, ) )

        def jobShellExecute( job_item ):
            pyauto.shellExecute( None, text, "", "" )

        def jobShellExecuteFinished( job_item ):
            pass

        job_item = ckit.JobItem( jobShellExecute, jobShellExecuteFinished )
        ckit.JobQueue.defaultQueue().enqueue(job_item)

        commandline.appendHistory( text )
        
        commandline.quit()

        return True

    def onStatusString( self, text ):
        return None


## コマンドラインでの計算機能
class commandline_Calculator:

    def __init__( self, main_window ):
        self.main_window = main_window

    def onCandidate( self, update_info ):
        return []
    
    def onEnter( self, commandline, text, mod ):
        
        from math import sin, cos, tan, acos, asin, atan
        from math import e, fabs, log, log10, pi, pow, sqrt

        try:
            result = eval(text)
        except:
            return False
        
        if isinstance(result,int):
            result_string = "%d" % result
        elif isinstance(result,float):
            result_string = "%f" % result
        else:
            return False

        commandline.appendHistory( text )
        
        if result_string!=text:

            print( "%s => %s" % ( text, result_string ) )
            commandline.setText( result_string )
            commandline.selectAll()
        
        return True

    def onStatusString( self, text ):
        return None


## コマンドラインでの 10進 <-> 16進 変換機能
class commandline_Int32Hex:

    def __init__( self, main_window ):
        self.main_window = main_window

    def onCandidate( self, update_info ):
        return []
    
    def onEnter( self, commandline, text, mod ):
    
        def base16to10(src):
            if src[:2].lower() != "0x":
                raise ValueError
            i = int( src, 16 )
            if i<0 or i>0xffffffff:
                raise ValueError
            if i>=0x80000000:
                dst = "%d" % ( -0x80000000 + ( i - 0x80000000 ) )
            else:
                dst = "%d" % i
            return dst    

        def base10to16(src):
            i = int( src, 10 )
            if i<-0x80000000 or i>=0x80000000:
                raise ValueError
            if i<0:
                dst = "0x%08x" % ( 0x80000000 + ( i + 0x80000000 ) )
            else:
                dst = "0x%08x" % i
            return dst
        
        text = text.strip()

        try:
            result_string = base10to16(text)
        except:
            try:
                result_string = base16to10(text)
            except:
                return False    

        commandline.appendHistory( text )
        
        if result_string!=text:

            print( "%s => %s" % ( text, result_string ) )
            commandline.setText( result_string )
            commandline.selectAll()
        
        return True

    def onStatusString( self, text ):
        return None
