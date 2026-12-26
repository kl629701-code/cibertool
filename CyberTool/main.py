import os
import sys
import traceback
from pathlib import Path

LOG = Path(__file__).with_name("error.log")

if __name__ == "__main__":
    try:
        if "ANDROID_ARGUMENT" in os.environ:  # exportaciones accesibles por USB
            from android.storage import app_storage_path
            from jnius import autoclass
            external = autoclass("org.kivy.android.PythonActivity").mActivity.getExternalFilesDir(None)
            os.chdir(external.getAbsolutePath() if external else app_storage_path())
        from ui.app import CyberToolApp
        CyberToolApp().run()
    except BaseException:  # incluye el sys.exit() de Kivy si no abre la ventana
        text = f"Python {sys.version}\n{traceback.format_exc()}"
        print(text)
        try:
            LOG.write_text(text, encoding="utf-8")
        except OSError:
            pass  # carpeta de solo lectura (Android)
        raise
