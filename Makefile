# SPDX-License-Identifier: Apache-2.0
# FLUIDFLY Makefile. On Windows without make, use: python scripts/ff.py <target>
PY ?= python

.PHONY: all binary native native-kernel test demo gate3 gate4 gate5 gate6 purity coverage bench size clean-local docs bundle compile verify nightly

all: binary test demo

binary:
	$(PY) scripts/build_binary.py

native:
	$(PY) scripts/build_native.py
	$(PY) scripts/smoke_native.py

native-kernel:
	$(PY) scripts/build_fast_tracers.py

test:
	$(PY) scripts/ff.py test

demo:
	$(PY) scripts/ff.py demo

gate3:
	$(PY) scripts/ff.py gate3

gate4:
	$(PY) scripts/ff.py gate4

gate5:
	$(PY) scripts/ff.py gate5

gate6:
	$(PY) scripts/ff.py gate6

purity:
	$(PY) scripts/ff.py purity

coverage:
	$(PY) scripts/ff.py coverage

bench:
	$(PY) scripts/ff.py bench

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
