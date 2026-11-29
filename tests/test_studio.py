import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unique_interface import Interface, multimodal_chat, theme_builder, create_app


class StudioTests(unittest.TestCase):
    def test_batch_and_dataset(self):
        from starlette.testclient import TestClient
        calls=[]
        def many(names):
            calls.append(names)
            return [name.upper() for name in names]
        app=Interface(str.upper).batch("predict",many)
        with TemporaryDirectory() as tmp:
            dataset=Path(tmp)/"rows.jsonl"
            with TestClient(create_app(app,dataset_file=dataset)) as client:
                r=client.post("/batch/predict",json={"batch":[["ada"],["bob"]]})
                self.assertEqual(r.json()["outputs"],[["ADA"],["BOB"]])
            self.assertEqual(calls,[["ada","bob"]])
            self.assertEqual(len(dataset.read_text().splitlines()),2)

    def test_multimodal_and_theme(self):
        chat=multimodal_chat(lambda msg,history:{"content":msg["text"],"tool":{"name":"echo"}})
        messages=chat.call("predict",[{"text":"hi","files":[{"name":"note","mime":"text/plain","data":"eA=="}]},[]])[0]
        self.assertEqual(messages[0]["attachments"][0]["data"],"eA==")
        self.assertEqual(messages[1]["tool"]["name"],"echo")
        self.assertIn("#ffffff",theme_builder().call("predict",["#ffffff","#171717","#111111"])[1])
