"""Build and prepare the Bike Ride Pygbag site for GitHub Pages or Vercel."""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD_WEB = ROOT / "build" / "web"
DOCS = ROOT / "docs"
BUILD_SCRIPT = ROOT / "build_web.py"
TITLE = "Bike Ride: Pixel Highway"

LOADER_CSS = r"""
<style id="bike-ride-mobile-style">
  html, body {
    width: 100%; height: 100%; min-height: 100%; margin: 0; padding: 0;
    overflow: hidden; background: #121314; touch-action: none;
    overscroll-behavior: none; -webkit-text-size-adjust: 100%;
    -webkit-user-select: none; user-select: none;
  }
  canvas.emscripten {
    width: 100vw !important; height: 100vh !important; height: 100dvh !important;
    object-fit: contain; image-rendering: pixelated; touch-action: none;
  }
  #infobox {
    box-sizing: border-box; min-width: 230px; max-width: min(88vw, 520px);
    padding: 20px 24px; border: 2px solid #ffd337; background: #211b16;
    color: #f1ede1; text-align: center; line-height: 1.45; font: 600 16px/1.45 Arial, sans-serif;
    box-shadow: 0 10px 36px #000a; border-radius: 8px; z-index: 1000000;
  }
  #infobox::before {
    content: ""; display: block; width: 28px; height: 28px; margin: 0 auto 12px;
    border: 4px solid #5a4c31; border-top-color: #ffd337; border-radius: 50%;
    animation: bike-ride-spin .8s linear infinite;
  }
  #infobox.error { border-color: #e45a4e; }
  #infobox.error::before {
    content: "!"; width: 30px; height: 30px; border: 0; color: #e45a4e;
    font: 800 28px/30px Arial, sans-serif; animation: none;
  }
  #infobox button {
    display: block; margin: 14px auto 0; padding: 10px 18px; border: 2px solid #ffd337;
    background: #30271d; color: #ffd337; font: 700 15px Arial, sans-serif;
    cursor: pointer; touch-action: manipulation;
  }
  #fullscreen-toggle {
    position: fixed; z-index: 10000; top: max(10px, env(safe-area-inset-top));
    left: 50%; transform: translateX(-50%); width: 42px; height: 36px;
    border: 2px solid #8f7430; border-radius: 4px; background: #211b16dd;
    color: #ffd337; font: 700 22px/1 Arial, sans-serif; cursor: pointer;
    touch-action: manipulation; opacity: .86;
  }
  #fullscreen-toggle:active { transform: translateX(-50%) scale(.94); }
  @keyframes bike-ride-spin { to { transform: rotate(360deg); } }
  @media (prefers-reduced-motion: reduce) { #infobox::before { animation-duration: 2s; } }
</style>
"""

LOADER_JS = r"""
<script id="bike-ride-loader">
(function () {
  let ready = false;
  let failed = false;
  const timeoutId = window.setTimeout(function () {
    if (!ready && !failed) fail("Game startup timed out. Check your connection and reload the page.");
  }, 90000);

  function box() { return document.getElementById("infobox"); }
  function fail(message) {
    if (ready) return;
    failed = true;
    const panel = box();
    if (!panel) return;
    panel.classList.add("error");
    panel.setAttribute("role", "alert");
    panel.textContent = message || "The game could not start. Reload the page and try again.";
    const retry = document.createElement("button");
    retry.type = "button";
    retry.textContent = "Reload game";
    retry.addEventListener("click", function () { window.location.reload(); });
    panel.appendChild(retry);
    panel.style.display = "block";
  }
  window.BikeRideLoader = {
    status: function (message) {
      if (ready || failed || !box()) return;
      box().textContent = message;
      box().style.display = "block";
    },
    ready: function () {
      if (ready) return;
      ready = true;
      window.clearTimeout(timeoutId);
      document.body.classList.add("game-ready");
      const panel = box();
      if (panel) panel.style.display = "none";
    },
    fail: fail
  };

  function fitFramebuffer() {
    if (typeof config !== "undefined") {
      const width = Math.max(320, window.innerWidth || 900);
      const height = Math.max(320, window.innerHeight || 700);
      config.fb_ar = width / height;
      config.fb_width = String(Math.round(width));
      config.fb_height = String(Math.round(height));
    }
    if (typeof window_resize === "function") window_resize();
  }
  fitFramebuffer();
  window.addEventListener("resize", fitFramebuffer, { passive: true });
  window.addEventListener("orientationchange", function () { window.setTimeout(fitFramebuffer, 150); }, { passive: true });
  window.addEventListener("error", function (event) {
    if (!ready && event && event.message) fail("A browser error stopped the game from starting. Reload the page to try again.");
  });
  window.addEventListener("unhandledrejection", function () {
    if (!ready) fail("A startup file could not be loaded. Check your connection and reload the page.");
  });

  document.addEventListener("DOMContentLoaded", function () {
    const canFullscreen = document.documentElement.requestFullscreen || document.documentElement.webkitRequestFullscreen;
    if (!canFullscreen) return;
    const button = document.createElement("button");
    button.id = "fullscreen-toggle";
    button.type = "button";
    button.title = "Toggle fullscreen";
    button.setAttribute("aria-label", "Toggle fullscreen");
    button.textContent = "⛶";
    button.addEventListener("click", async function () {
      try {
        if (document.fullscreenElement || document.webkitFullscreenElement) {
          if (document.exitFullscreen) await document.exitFullscreen();
          else if (document.webkitExitFullscreen) document.webkitExitFullscreen();
        } else if (document.documentElement.requestFullscreen) {
          await document.documentElement.requestFullscreen();
        } else if (document.documentElement.webkitRequestFullscreen) {
          document.documentElement.webkitRequestFullscreen();
        }
        window.setTimeout(fitFramebuffer, 100);
      } catch (error) {
        button.title = "Fullscreen is unavailable in this browser";
      }
    });
    document.body.appendChild(button);
  });
})();
</script>
"""


def replace_once(source: str, old: str, new: str, description: str) -> str:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"Could not apply {description}: expected one matching template block, found {count}.")
    return source.replace(old, new, 1)


def prepare_loader(html: str) -> str:
    # The game has no audio/video, so it should not wait for a media gesture.
    media_gate = re.compile(
        r"    # test/wait user media interaction\n.*?\n    # start async top level machinery",
        re.DOTALL,
    )
    html, count = media_gate.subn(
        "    # This game does not use audio or video; never block startup on a media gesture.\n\n"
        "    # start async top level machinery",
        html,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Pygbag media-gate block was not found; refusing to leave a gesture wait in the browser build.")

    preload = (
        "    # wait preloading complete : that includes images and wasm compilation of bundled modules\n"
        "    while embed.counter()<0:\n"
        "        await asyncio.sleep(.1)"
    )
    bounded_preload = (
        "    # Wait at most 90 seconds for bundled assets and WebAssembly modules.\n"
        "    for _startup_tick in range(900):\n"
        "        if embed.counter() >= 0:\n"
        "            break\n"
        "        await asyncio.sleep(.1)\n"
        "    else:\n"
        "        try:\n"
        "            platform.window.BikeRideLoader.fail(\"The game files did not finish loading. Check your connection and reload.\")\n"
        "        except Exception:\n"
        "            pass\n"
        "        return"
    )
    html = replace_once(html, preload, bounded_preload, "bounded Pygbag preloader")

    source_call = "    await shell.source(main, callback=ui_callback)"
    guarded_source_call = (
        "    try:\n"
        "        await shell.source(main, callback=ui_callback)\n"
        "    except Exception as startup_error:\n"
        "        try:\n"
        "            platform.window.BikeRideLoader.fail(\"The game failed while starting. Reload the page and try again.\")\n"
        "        except Exception:\n"
        "            pass\n"
        "        print(\"Bike Ride startup failed:\", startup_error)\n"
        "        return"
    )
    html = replace_once(html, source_call, guarded_source_call, "startup exception handler")

    # Convert uncaught Python bootstrap errors into a visible reload prompt.
    runner = re.compile(r"asyncio\.run\(\s*custom_site\(\)\s*\)")
    html, count = runner.subn(
        "try:\n"
        "    asyncio.run(custom_site())\n"
        "except Exception as startup_error:\n"
        "    try:\n"
        "        platform.window.BikeRideLoader.fail(\"The game could not initialize. Reload the page and try again.\")\n"
        "    except Exception:\n"
        "        pass\n"
        "    print(\"Bike Ride bootstrap failed:\", startup_error)",
        html,
        count=1,
    )
    if count != 1:
        raise RuntimeError("Pygbag custom_site runner was not found; refusing to emit an unguarded browser build.")

    html = re.sub(
        r'<meta name="viewport"[^>]*>\s*<meta name="viewport"[^>]*>',
        '<meta name="viewport" content="width=device-width, height=device-height, initial-scale=1, maximum-scale=1, viewport-fit=cover">',
        html,
        count=1,
    )
    html = replace_once(
        html,
        '<div id="infobox">Loading, please wait ...</div>',
        '<div id="infobox" role="status" aria-live="polite">Loading, please wait ...</div>',
        "accessible loading panel",
    )
    html = html.replace('platform.document.body.style.background = "#7f7f7f"',
                        'platform.document.body.style.background = "#121314"')
    html = html.replace("canvas.emscripten {", "canvas.emscripten {\n            touch-action: none;\n            image-rendering: pixelated;")
    if "id=\"bike-ride-loader\"" not in html:
        html = html.replace("</head>", LOADER_CSS + LOADER_JS + "\n</head>", 1)
    if "id=\"bike-ride-loader\"" not in html or "BikeRideLoader" not in html:
        raise RuntimeError("Loader controls were not added to the generated index.html.")
    return html


def main() -> None:
    if sys.version_info[:2] != (3, 12):
        raise SystemExit(f"Use Python 3.12 to build the checked-in game; found {sys.version.split()[0]}.")
    command = [
        sys.executable, "-m", "pygbag", "--build", "--ume_block", "0",
        "--title", TITLE, ".",
    ]
    print("Building Pygbag browser output with:", " ".join(command))
    # docs/ is generated output, not game source. Move it outside the project
    # while Pygbag packs files so old APKs and archives cannot be nested inside
    # the new browser bundle. Restore it even if the build fails.
    with tempfile.TemporaryDirectory(prefix="bike-ride-docs-") as temporary:
        saved_docs = Path(temporary) / "docs"
        saved_builder = Path(temporary) / "build_web.py"
        moved_docs = False
        moved_builder = False
        if DOCS.exists():
            shutil.move(str(DOCS), saved_docs)
            moved_docs = True
        if BUILD_SCRIPT.exists():
            shutil.move(str(BUILD_SCRIPT), saved_builder)
            moved_builder = True
        try:
            subprocess.run(command, cwd=ROOT, check=True)
        finally:
            if DOCS.exists():
                shutil.rmtree(DOCS)
            if moved_docs and saved_docs.exists():
                shutil.move(str(saved_docs), DOCS)
            if moved_builder and saved_builder.exists():
                shutil.move(str(saved_builder), BUILD_SCRIPT)
    generated_index = BUILD_WEB / "index.html"
    if not generated_index.is_file():
        raise SystemExit(f"Pygbag did not create {generated_index}")

    html = prepare_loader(generated_index.read_text(encoding="utf-8"))
    generated_index.write_text(html, encoding="utf-8", newline="\n")
    if DOCS.exists():
        shutil.rmtree(DOCS)
    shutil.copytree(BUILD_WEB, DOCS)
    (DOCS / ".nojekyll").touch()
    required = (
        "index.html", "bike-ride-pixel-highway.tar.gz", "bike-ride-pixel-highway.apk", "favicon.png", ".nojekyll"
    )
    missing = [name for name in required if not (DOCS / name).is_file()]
    if missing:
        raise SystemExit("Build output is missing required docs files: " + ", ".join(missing))
    print("Browser build ready in docs/:", ", ".join(required))


if __name__ == "__main__":
    main()
