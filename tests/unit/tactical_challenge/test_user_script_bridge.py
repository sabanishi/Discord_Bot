from pathlib import Path
import json
import subprocess
import unittest


USER_SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "resources" / "userscripts"
NATIVE_SCRIPT = USER_SCRIPTS_DIR / "tactical_challenge.user.js"
BRIDGE_SCRIPT = USER_SCRIPTS_DIR / "tactical_challenge-bridge.user.js"


class UserScriptBridgeTest(unittest.TestCase):
    def test_native_script_owns_scrapbox_ui_and_sends_browser_message(self):
        source = NATIVE_SCRIPT.read_text(encoding="utf-8")

        self.assertIn("scrapbox.PageMenu.addMenu", source)
        self.assertIn("window.postMessage", source)
        self.assertIn('showStatus("対象ページを確認しています…")', source)
        self.assertIn('showStatus("リファクタしています…")', source)
        self.assertIn('[戦術対抗戦リファクタ]', source)
        self.assertNotIn("GM.xmlHttpRequest", source)

    def test_bridge_owns_only_privileged_external_request(self):
        source = BRIDGE_SCRIPT.read_text(encoding="utf-8")

        self.assertIn("// @grant        GM.xmlHttpRequest", source)
        self.assertIn("// @connect      discord-bot-5wni.onrender.com", source)
        self.assertIn("GM.xmlHttpRequest({", source)
        self.assertIn('[戦術対抗戦リファクタ中継]', source)
        self.assertNotIn("PageMenu", source)

    def test_native_script_and_bridge_complete_refactor_request(self):
        harness = r"""
const fs = require("fs");
const vm = require("vm");
const nativeSource = fs.readFileSync(process.argv[1], "utf8");
const bridgeSource = fs.readFileSync(process.argv[2], "utf8");
const processResult = process.argv[3];
const result = JSON.parse(processResult);
const listeners = new Map();
const alerts = [];
const logs = [];
let reloadCalled = false;
let menu;
let statusElement;
const document = {
  getElementById: () => statusElement,
  createElement: () => ({ style: {} }),
  body: { append: (element) => { statusElement = element; } },
};
const window = {
  alert: (message) => alerts.push(message),
  addEventListener: (type, callback) => {
    const callbacks = listeners.get(type) ?? [];
    callbacks.push(callback);
    listeners.set(type, callbacks);
  },
  removeEventListener: (type, callback) => {
    listeners.set(type, (listeners.get(type) ?? []).filter((item) => item !== callback));
  },
  postMessage: (data) => {
    setTimeout(() => {
      for (const callback of listeners.get("message") ?? []) {
        callback({ source: null, data });
      }
    }, 0);
  },
};
const context = {
  window,
  scrapbox: {
    Project: { name: "project" },
    Page: { title: "対象ページ" },
    PageMenu: { addMenu: (value) => { menu = value; } },
  },
  fetch: async (url) => ({
    ok: url === "/api/pages/v2/project/" + encodeURIComponent("戦術対抗戦_シーズン一覧"),
    json: async () => ({ lines: [{ text: " [対象ページ]" }] }),
  }),
  GM: {
    xmlHttpRequest: (options) => setTimeout(() => options.onload({
      status: 200,
      responseText: processResult,
    }), 0),
  },
  crypto: { randomUUID: () => "request-id" },
  location: { origin: "https://scrapbox.io", reload: () => { reloadCalled = true; } },
  document,
  console: { log: (...values) => logs.push(values.join(" ")), error: (...values) => logs.push(values.join(" ")) },
  setTimeout,
  clearTimeout,
  Promise,
};
vm.createContext(context);
vm.runInContext(bridgeSource, context);
vm.runInContext(nativeSource, context);
if (!menu) throw new Error("ScrapboxのPageMenuへ登録されていません");
menu.onClick();
if (statusElement?.textContent !== "対象ページを確認しています…") {
  throw new Error(`クリック直後の表示が不正です: ${statusElement?.textContent}`);
}
setTimeout(() => {
  if (result.failed_icons?.length) {
    const message = alerts.join("\n");
    if (!message.includes("アリス(臨戦)") || !message.includes("Gyazo upload failed")) {
      throw new Error(`失敗理由がありません: ${message}`);
    }
    if (message.includes("変更はありませんでした")) throw new Error("失敗を変更なしと表示しています");
    if (reloadCalled !== (result.changed_lines > 0)) throw new Error("再読み込み条件が不正です");
    return;
  }
  if (!alerts.some((message) => message.includes("変更行: 2行") && message.includes("新規アイコン: 1件"))) {
    throw new Error(`完了通知が不正です: ${JSON.stringify(alerts)}`);
  }
  if (!logs.some((message) => message.includes("ボタンが押されました"))) {
    throw new Error(`クリックログがありません: ${JSON.stringify(logs)}`);
  }
  if (!logs.some((message) => message.includes("Bot APIから応答を受信"))) {
    throw new Error(`API応答ログがありません: ${JSON.stringify(logs)}`);
  }
  if (!logs.some((message) => message.includes("リファクタが完了しました"))) {
    throw new Error(`完了ログがありません: ${JSON.stringify(logs)}`);
  }
  if (!reloadCalled) throw new Error("成功後にページが再読み込みされていません");
}, 30);
"""
        for summary in (
            {"changed_lines": 2, "created_icons": 1},
            {"changed_lines": 0, "created_icons": 0, "failed_icons": [
                {"student_name": "アリス(臨戦)", "reason": "Gyazo upload failed"},
            ]},
            {"changed_lines": 2, "created_icons": 1, "failed_icons": [
                {"student_name": "アリス(臨戦)", "reason": "Gyazo upload failed"},
            ]},
        ):
            with self.subTest(summary=summary):
                result = subprocess.run(
                    ["node", "-e", harness, str(NATIVE_SCRIPT), str(BRIDGE_SCRIPT), json.dumps(summary)],
                    check=False, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)



if __name__ == "__main__":
    unittest.main()
