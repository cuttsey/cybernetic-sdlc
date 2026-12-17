.PHONY: trace gaps demo-secondhand test validate checks loop demo demo-scope demo-gaming demo-attempts demo-hidden demo-unmodelled demo-all model chain report summary goals goals-tree goals-test goals-sight sources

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

demo-hidden:
	-$(STEER) --overlay scenarios/hidden-group loop --intent $(INTENT); echo "exit code $$?"

demo-unmodelled:
	-$(STEER) --overlay scenarios/unmodelled-demand loop --intent $(INTENT); echo "exit code $$?"

demo-secondhand:
	-$(STEER) --overlay scenarios/second-hand loop --intent $(INTENT); echo "exit code $$?"

demo-all: demo demo-scope demo-gaming demo-attempts demo-hidden demo-unmodelled demo-secondhand

trace:
	$(STEER) trace --intent $(INTENT)

gaps:
	$(STEER) gaps --intent $(INTENT)

model:
	$(STEER) model --intent $(INTENT)

chain:
	$(STEER) chain --intent $(INTENT)

report:
	$(STEER) report --intent $(INTENT)

summary:
	$(STEER) summary --intent $(INTENT)

goals:
	$(STEER) goals

goals-tree:
	$(STEER) goals tree

goals-test:
	$(STEER) goals test

goals-sight:
	$(STEER) goals sight --intent $(INTENT)

sources:
	$(STEER) sources
