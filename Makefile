.PHONY: reproduce test

reproduce:
	python -m mmbench

test:
	pytest
