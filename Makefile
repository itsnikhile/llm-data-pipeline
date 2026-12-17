install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

test:
	pytest tests/ -v

demo:
	python main.py demo

gif:
	python scripts/make_readme_gifs.py
