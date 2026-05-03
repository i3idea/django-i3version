.PHONY: virtualenv_create
virtualenv_create:
	@echo "Creating virtualenv"
	@python3 -m venv venv

.PHONY: virtualenv_activate
virtualenv_activate:
	@echo "Activating virtualenv"
	@echo "run 'source venv/bin/activate'"


.PHONY: install_dev
install_dev:
	@echo "Install dev dependencies"
	@pip install -r requirements.txt


.PHONY: test
test:
	@echo "Running tests"
	@DJANGO_SETTINGS_MODULE=test_settings python -m django test django_i3version


.PHONY: package_build
package_build:
	@echo "Clean old package build"
	@rm -rf dist
	@rm -rf build
	@rm -rf django_i3version.egg-info
	@echo "Building package"
	@python setup.py sdist bdist_wheel


.PHONY: package_upload
package_upload:
	@echo "Upload package"
	@twine upload dist/* --verbose


.PHONY: urls
urls:
	@echo "https://github.com/sajlx/django-i3version"
	@echo "https://pypi.org/project/django-i3version/"
