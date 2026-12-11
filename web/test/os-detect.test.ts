import { describe, expect, it } from "vitest";
import { OS_NAME_JS } from "../src/views/public";

const detect = new Function(`return (${OS_NAME_JS})`)() as (nav: object) => string;

const MAC_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15";

describe("下載頁的作業系統判斷", () => {
  it.each([
    ["Windows", { userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/145.0", platform: "Win32", maxTouchPoints: 10 }, ""],
    ["macOS", { userAgent: MAC_UA, platform: "MacIntel", maxTouchPoints: 0 }, "macOS"],
    ["iPadOS 桌面版網站", { userAgent: MAC_UA, platform: "MacIntel", maxTouchPoints: 5 }, "iPadOS"],
    ["iPad 行動版網站", { userAgent: "Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X)", platform: "iPad", maxTouchPoints: 5 }, "iPadOS"],
    ["iPhone", { userAgent: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)", platform: "iPhone", maxTouchPoints: 5 }, "iOS"],
    ["Android", { userAgent: "Mozilla/5.0 (Linux; Android 15; Pixel 9)", platform: "Linux armv8l", maxTouchPoints: 5 }, "Android"],
    ["ChromeOS", { userAgent: "Mozilla/5.0 (X11; CrOS x86_64 16000.0.0)", platform: "Linux x86_64", maxTouchPoints: 0 }, "ChromeOS"],
    ["Linux", { userAgent: "Mozilla/5.0 (X11; Linux x86_64) Firefox/140.0", platform: "Linux x86_64", maxTouchPoints: 0 }, "Linux"],
    ["Client Hints", { userAgent: "", userAgentData: { platform: "macOS" }, maxTouchPoints: 0 }, "macOS"],
  ])("%s", (_name, nav, expected) => {
    expect(detect(nav)).toBe(expected);
  });
});
