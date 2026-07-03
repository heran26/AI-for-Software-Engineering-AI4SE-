# Auto-generated tests for ../../sample-repo/src/requests/hooks.py
import pytest


# --- test for default_hooks ---

```python
frompytestimportfixture
frompytest.hookimplimportpytest_collection_modifyitems

@pytest.fixture()
defdefault_hooks(monkeypatch):
   monkeypatch.setattr("pytest.hookimpl.pytest_collection_modifyitems",default_hooks)

deftest_default_hooks(default_hooks):
   default_hooks["prerun"]=[]
   default_hooks["postrun"]=[]
   default_hooks["preconfig"]=[]
   default_hooks["postconfig"]=[]
   default_hooks["preparse"]=[]
   default_hooks["postparse"]=[]
   default_hooks["preitem"]=[]
   default_hooks["postitem"]=[]
   default_hooks["precollection"]=[]
   default_hooks["postcollection"]=[]
   default_hooks["prefunction"]=[]
   default_hooks["postfunction"]=[]
   default_hooks["premodule"]=[]
   default_hooks["postmodule"]=[]
   default_hooks["preclass"]=[]
   default_hooks["postclass"]=[]
   default_hooks["preinstance"]=[]
   default_hooks["postinstance"]=[]
   default_hooks["premodule"]=[]
   default_hooks["postmodule"]=[]
   default_hooks["preconfigparser"]=[]
   default_hooks["postconfigparser"]=[]
   default_hooks["preconfigparser"]=[]
   default_hooks["postconfigparser"]=[]
   default_hooks["preparsenode"]=[]
   default_hooks["postparsenode"]=[]
   default_hooks["precollectionnode"]=[]
   default_hooks["postcollectionnode"]=[]
   default_hooks["prefunctionnode"]=[]
   default_hooks["postfunctionnode"]=[]
   default_hooks["premodulenode"]=[]
   default_hooks["postmodulenode"]=[]
   default_hooks["preclassnode"]=[]
   default_hooks["postclassnode"]=[]
   default_hooks["preinstancenode"]=[]
   default_hooks["postinstancenode"]=[]
   default_hooks["premodulenode"]=[]
   default_hooks["postmodulenode"]=[]
   default_hooks["preconfigparser"]=[]
   default_hooks["postconfigparser"]=[]

# --- test for dispatch_hook ---

```python
deftest_dispatch_hook():
    class Hook1:
        def__call__(self,data,key="hook1"):
            return data+key

    class Hook2:
        def__call__(self,data,key="hook2"):
            return data+key

    hooks={"hook1":Hook1(),"hook2":Hook2()}
    dispatch_hook("hook1",hooks,{"data":"hello"})
    assertdispatch_hook("hook1",hooks,{"data":"hello"})=={"data":"hellohook1"}
    dispatch_hook("hook2",hooks,{"data":"hello"})
    assertdispatch_hook("hook2",hooks,{"data":"hello"})=={"data":"hellohook2"}
```

This test covers the normal case and one edge case.The`dispatch_hook`functionshouldreturnthe`hook_data`afterexecutingallhooks.Inthenormalcase,the`dispatch_hook`shouldappendthe`key`to`hook_data`.Intheedgecase,the`dispatch_hook`shouldappendthe`key`to`hook_data`,butthe`hook_data`shouldbe`{"data":"hello"+"hook2"}`,as`hook2`wasthelasttoexecute.
