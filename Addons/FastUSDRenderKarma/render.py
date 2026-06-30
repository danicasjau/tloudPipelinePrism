import os
import subprocess
import sys


def run_houdini_script(script_path, extra_args=None):
    if not os.path.exists(script_path):
        print(f"Error: Target script not found at {script_path}")
        return False

    hython_executable = (r"C:\Program Files\Side Effects Software\Houdini 21.0.440\bin\hython.exe")

    if not os.path.exists(hython_executable):
        print(
            f"Specified hython path not found: {hython_executable}. "
            "Falling back to system environment PATH."
        )
        hython_executable = "hython"

    cmd = [hython_executable, script_path]
    if extra_args:
        cmd.extend(extra_args)

    print(f"Launching Houdini background engine via command:\n {' '.join(cmd)}\n")

    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,  # Line-buffered
        )

        if process.stdout:
            for line in process.stdout:
                print(f"[Houdini]: {line}", end="")

        return_code = process.wait()

        if return_code == 0:
            print("\nHoudini background task completed successfully!")
            return True
        else:
            print(f"\nHoudini exited with an error. Return code: {return_code}")
            return False

    except FileNotFoundError:
        print("CRITICAL: Could not find the 'hython' executable. Check your paths.")
        return False
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return False

def fastRun(ARGS_FOR_SCRIPT):
    print("Gotten args: ", ARGS_FOR_SCRIPT)
    TARGET_SCRIPT = os.path.abspath("nodePreparation.py")
    run_houdini_script(TARGET_SCRIPT, extra_args=ARGS_FOR_SCRIPT)

   