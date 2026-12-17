"""Stop before generating a combination the template doesn't support."""
import sys

if "{{ cookiecutter.kind }}" == "software" and {{ cookiecutter.ml }}:
    sys.exit("ML tracking is for data projects: its runs are an output of the data pipeline. "
             "Choose kind=data, or answer no to ML.")
