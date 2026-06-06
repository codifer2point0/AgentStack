import sys
sys.path.insert(0, r"C:\Users\codys\projects\OllamaFleet")
import agents.manager_agent as manager
import agents.specialty_web_agent as webmod

class FakeWebAgent:
    def run(self, text):
        return "web-ok"

webmod.WebAgent = FakeWebAgent
out = manager.route_message("/ddg latest ai")
print(repr(out))
