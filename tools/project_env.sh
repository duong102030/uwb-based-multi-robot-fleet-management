# Bash environment shared by the Linux and Git Bash launch scripts.
# Source after changing to the project root. Paths are relative to that root.
case "$(uname -s)" in
  MINGW*|MSYS*)
    project_python=".venv/Scripts/python.exe"
    bootstrap_python="${PYTHON:-python}"
    ;;
  Linux*)
    project_python=".venv/bin/python"
    bootstrap_python="${PYTHON:-python3}"
    ;;
  *)
    echo "Use Bash on Linux or Git Bash on Windows." >&2
    exit 1
    ;;
esac

# Git Bash can see a terminal even when native Windows Python sees a pipe.
simulator_prompt_args=()
if [[ -t 0 ]]; then
  simulator_prompt_args+=(--prompt-path)
fi

require_project_python() {
  if [[ ! -x "$project_python" ]]; then
    echo "Run ./setup.sh first in this checkout." >&2
    exit 1
  fi
}
