#include <string>
#include <vector>
#include <list>

#include <windows.h>
#include <shellapi.h>

#if defined(_DEBUG)
#undef _DEBUG
#include "python.h"
#define _DEBUG
#else
#include "python.h"
#endif

// 開発時(Debug 構成)に参照する Python のインストール先。
// Release 構成では exe と同じディレクトリを Python home として使う。
#define PYTHON_INSTALL_PATH L"c:\\Python313"

//--------------------------------------

// Python の初期化設定を組み立てる。
// Py_SetPythonHome / Py_SetPath / PySys_SetArgv は Python 3.11 で非推奨となり、
// Py_SetPath は 3.13 で削除されたため、PyConfig API を使う。
static void SetupPythonConfig( PyConfig * config, const std::wstring & exe_dir )
{
	PyStatus status;

	// コマンドライン引数は PyConfig_SetArgv でそのまま sys.argv に渡す
	config->parse_argv = 0;
	config->site_import = 1;

#if defined(_DEBUG)
	status = PyConfig_SetString( config, &config->home, PYTHON_INSTALL_PATH );
#else
	status = PyConfig_SetString( config, &config->home, exe_dir.c_str() );
#endif //_DEBUG
	if( PyStatus_Exception(status) )
	{
		PyConfig_Clear( config );
		Py_ExitStatusException( status );
	}

	// モジュール検索パス。以前は ";" 区切りの 1 本の文字列を Py_SetPath に渡していたが、
	// PyConfig では module_search_paths に 1 件ずつ積む。
	{
		std::vector< std::wstring > search_path_list;

		search_path_list.push_back( exe_dir + L"/extension" );

#if defined(_DEBUG)
		search_path_list.push_back( exe_dir );
		search_path_list.push_back( exe_dir + L"/.." );
		search_path_list.push_back( std::wstring(PYTHON_INSTALL_PATH) + L"\\Lib" );
		search_path_list.push_back( std::wstring(PYTHON_INSTALL_PATH) + L"\\Lib\\site-packages" );
		search_path_list.push_back( std::wstring(PYTHON_INSTALL_PATH) + L"\\DLLs" );
#else
		search_path_list.push_back( exe_dir + L"/library.zip" );
		search_path_list.push_back( exe_dir + L"/lib" );
#endif

		for( size_t i=0; i<search_path_list.size(); i++ )
		{
			status = PyWideStringList_Append( &config->module_search_paths, search_path_list[i].c_str() );
			if( PyStatus_Exception(status) )
			{
				PyConfig_Clear( config );
				Py_ExitStatusException( status );
			}
		}

		config->module_search_paths_set = 1;
	}

	// sys.argv
	{
		wchar_t * cmdline = GetCommandLine();

		int argc = 0;
		wchar_t ** argv = CommandLineToArgvW( cmdline, &argc );
		if( argv != NULL )
		{
			status = PyConfig_SetArgv( config, argc, argv );

			LocalFree( argv );

			if( PyStatus_Exception(status) )
			{
				PyConfig_Clear( config );
				Py_ExitStatusException( status );
			}
		}
	}
}

//--------------------------------------

int AppMain()
{
	std::wstring exe_dir;

	// Get exe's directory
	{
		wchar_t exe_path_buf[MAX_PATH + 1];
		GetModuleFileName(NULL, exe_path_buf, MAX_PATH);

		exe_dir = exe_path_buf;

		size_t last_backslash_pos = exe_dir.find_last_of(L"\\/");
		if (last_backslash_pos >= 0)
		{
			exe_dir = exe_dir.substr(0, last_backslash_pos);
		}
		else
		{
			exe_dir = L"";
		}
	}

	// Setup environment variable "PATH"
	{
		std::wstring env_path;

		wchar_t tmp_buf[1];
		DWORD ret = GetEnvironmentVariable(L"PATH", tmp_buf, 0);
		if (ret > 0)
		{
			DWORD len = ret;
			wchar_t * buf = (wchar_t*)malloc((len + 1) * sizeof(wchar_t));

			GetEnvironmentVariable(L"PATH", buf, (len + 1) * sizeof(wchar_t));

			env_path = buf;

			free(buf);
		}

		env_path = exe_dir + L"/lib;" + env_path;

		SetEnvironmentVariable(L"PATH", env_path.c_str());
	}

	// enable DPI handling
	SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);

	// Initialization
	{
		PyStatus status;
		PyConfig config;

		PyConfig_InitPythonConfig( &config );

		SetupPythonConfig( &config, exe_dir );

		status = Py_InitializeFromConfig( &config );

		PyConfig_Clear( &config );

		if( PyStatus_Exception(status) )
		{
			Py_ExitStatusException( status );
		}
	}

	// Execute python side main script
	{
		PyObject * module = PyImport_ImportModule("clnch_main");
		if (module == NULL)
		{
			PyErr_Print();
		}

		Py_XDECREF(module);
		module = NULL;
	}

	// Termination
	Py_Finalize();

	return 0;
}

#if ! defined(_DEBUG)

int WINAPI WinMain(
	HINSTANCE hInstance,      /* handle to current instance */
	HINSTANCE hPrevInstance,  /* handle to previous instance */
	LPSTR lpCmdLine,          /* pointer to command line */
	int nCmdShow              /* show state of window */
	)
{
	return AppMain();
}

#else

int main(int argc, const char * argv[])
{
	return AppMain();
}

#endif
