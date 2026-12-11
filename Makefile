.PHONY: test validate checks loop demo demo-scope demo-gaming demo-attempts demo-all report

PY ?= python3
AS_OF ?= 2026-12-11
INTENT ?= INT-0001
STEER = $(PY) -m steer --as-of $(AS_OF)

test:
	$(PY) -m unittest discover -s tests -t . -v

validate:
	$(STEER) validate
	$(PY) -m steer verify-standards

checks:
	$(STEER) checks --intent $(INTENT)

loop: checks
	$(STEER) loop --intent $(INTENT)

demo: validate loop

demo-scope:
	-$(STEER) --overlay scenarios/scope-breach loop --intent $(INTENT); echo "exit code $$?"

demo-gaming:
	-$(STEER) --overlay scenarios/gaming loop --intent $(INTENT); echo "exit code $$?"

demo-attempts:
	-$(STEER) --overlay scenarios/attempts loop --intent $(INTENT); echo "exit code $$?"

demo-all: demo demo-scope demo-gaming demo-attempts

report:
	$(STEER) report --intent $(INTENT)
