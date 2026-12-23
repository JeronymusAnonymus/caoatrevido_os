import pathlib, unittest
ROOT = pathlib.Path(__file__).resolve().parents[2]
class MickeyAi(unittest.TestCase):
    def test_ai_sem_login_fallback(self):
        premium=(ROOT/"site/premium.js").read_text()
        app=(ROOT/"site/app/app.js").read_text()
        index=(ROOT/"site/app/index.html").read_text()
        self.assertIn("MICKEY_SYSTEM_PROMPT",premium)
        self.assertIn("Oh Oh!",premium)
        self.assertIn("data-mickey-ai-src",index)
        self.assertIn("cleanMickeyAiReply",app)
        self.assertIn("mickeyReply(text)",app)  # fallback local
        self.assertIn("27.12.16",(ROOT/"os-image/VERSION.json").read_text())
if __name__=="__main__": unittest.main()
