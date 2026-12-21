# SPDX-License-Identifier: Apache-2.0
# FLUIDFLY Makefile. On Windows without make, use: python scripts/ff.py <target>
PY ?= python

.PHONY: all test demo gate3 gate4 purity size clean-local docs bundle compile verify nightly

all: test demo

test:
	$(PY) scripts/ff.py test

demo:
	$(PY) scripts/ff.py demo

gate3:
	$(PY) scripts/ff.py gate3

gate4:
	$(PY) scripts/ff.py gate4

purity:
	$(PY) scripts/ff.py purity

size:
	$(PY) scripts/ff.py size

clean-local:
	$(PY) scripts/ff.py clean-local

docs:
	$(PY) scripts/ff.py docs

bundle:
	$(PY) scripts/ff.py bundle --profile core

compile:
	$(PY) scripts/ff.py compile --subset 20000

verify:
	$(PY) scripts/ff.py verify

nightly:
	$(PY) scripts/ff.py nightly
