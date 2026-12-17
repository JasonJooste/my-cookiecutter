# The template's own tasks (a generated project has its own Makefile).
#
#   make eval-reviewer   measure the reviewer of document changes on evals/reviewer/cases.json:
#                        false passes, false fails, flips. Costs a model call per case per run.
#                        ARGS="--runs 5 --model <model>" to change how; see evals/run_reviewer.py.

.PHONY: help eval-reviewer

help:
	@sed -n '/^#/!q; s/^# \{0,1\}//p' Makefile

eval-reviewer:
	@python3 evals/run_reviewer.py $(ARGS)
