#include "strutil.h"
#include "pythonutil.h"

bool PythonUtil::PyStringToString( const PyObject * pystr, std::string * str )
{
	if( PyUnicode_Check(pystr) )
	{
		// PyUnicode_AS_UNICODE / PyUnicode_GET_SIZE は Python 3.12 で削除された
		Py_ssize_t wlen = 0;
		wchar_t * wstr = PyUnicode_AsWideCharString( const_cast<PyObject*>(pystr), &wlen );
		if( wstr == NULL )
		{
			*str = "";
			return false;
		}
		*str = StringUtil::WideCharToMultiByte( wstr, (int)wlen );
		PyMem_Free( wstr );
		return true;
	}
	else
	{
		PyErr_SetString( PyExc_TypeError, "must be string or unicode." );
		*str = "";
		return false;
	}
}

bool PythonUtil::PyStringToWideString( const PyObject * pystr, std::wstring * str )
{
	if( PyUnicode_Check(pystr) )
	{
		// PyUnicode_AS_UNICODE は Python 3.12 で削除された
		Py_ssize_t wlen = 0;
		wchar_t * wstr = PyUnicode_AsWideCharString( const_cast<PyObject*>(pystr), &wlen );
		if( wstr == NULL )
		{
			*str = L"";
			return false;
		}
		str->assign( wstr, wlen );
		PyMem_Free( wstr );
		return true;
	}
	else
	{
		PyErr_SetString( PyExc_TypeError, "must be string or unicode." );
		*str = L"";
		return false;
	}
}
