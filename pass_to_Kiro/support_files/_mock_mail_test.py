# Run from the pass_to_Kiro folder: python support_files\_mock_mail_test.py
import json, os, tempfile, urllib.error
tmp = tempfile.mkdtemp().replace("\\", "/")
nb = json.load(open("frankenstein_hvi_colab_direct_3d-v4.ipynb", encoding="utf-8"))
exec("".join(nb["cells"][3]["source"]).replace("/content", tmp), globals())
exec(open("support_files/_kiro_cell.py", encoding="utf-8").read().replace("/content", tmp), globals())
base = start_mock_mail_server()
try:
    _post_json(base + "/api/send", {"to": "someone@real.com", "subject": "x", "body": "x", "attachments": []})
except urllib.error.HTTPError as e:
    print("unknown mailbox rejected:", e.code)
print("counts:", {k: len(v) for k, v in MAILBOXES.items()})
print(sorted(os.listdir(tmp + "/kiro_outbox/mailboxes/fire.chief@mock-city.example")))
