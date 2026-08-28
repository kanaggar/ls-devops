echo 'Creating python virtual environment ".venv"'
python3.11 -m venv ../../../.venv

echo 'Installing dependencies from "requirements.txt" into virtual environment'
../../../.venv/bin/python3.11 -m pip install -r requirements.txt

echo "Starting app"
echo starting the app at http://127.0.0.1:8000
../../../.venv/bin/python3.11 -m uvicorn main:app --reload --port 8000 --host 0.0.0.0 --reload-exclude 'backend/app/matrix/tools/*' --env-file ../../../.env 
