import subprocess
import requests
import pickle
import httpx

# ruleid: tayar-python-eval
eval("1+1")
# ok: tayar-python-eval
int("1")
# ruleid: tayar-python-exec
exec("x=1")
# ok: tayar-python-exec
print("x=1")
# ruleid: tayar-python-shell
subprocess.run("echo test", shell=True)
# ok: tayar-python-shell
subprocess.run(["echo", "test"], shell=False)
# ruleid: tayar-python-tls
requests.get("https://example.invalid", verify=False)
# ok: tayar-python-tls
requests.get("https://example.invalid", verify=True)
# ruleid: tayar-python-tls
httpx.AsyncClient(verify=False)
# ruleid: tayar-python-pickle
pickle.loads(b"")
# ok: tayar-python-pickle
bytes()
