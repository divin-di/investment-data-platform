.PHONY: test clean-demo breaks-demo verify
test:
	python -m unittest discover -s tests -v
clean-demo:
	python -m investment_platform.run generate --out build/clean_input --trades 12000
	python -m investment_platform.run build --landing build/clean_input --out build/clean --require-ready
breaks-demo:
	python -m investment_platform.run generate --out build/breaks_input --trades 12000 --scenario breaks
	python -m investment_platform.run build --landing build/breaks_input --out build/breaks
verify:
	python tests/verify_demo.py build/clean build/breaks
