"""Setuptools entry point for django-i3version."""
from pathlib import Path

from setuptools import setup


this_directory = Path(__file__).parent
long_description = (this_directory / "README.md").read_text(encoding="utf-8")


setup(
    name='django_i3version',
    version='0.0.2',
    description='Reusable Django app to track release versions and notify users when a new version is published.',
    long_description=long_description,
    long_description_content_type='text/markdown',
    url='https://github.com/sajlx/django-i3version',
    author='Ivan Bettarini',
    author_email='ivan.bettarini@gmail.com',
    license='GNU General Public License v3.0',
    packages=[
        'django_i3version',
        'django_i3version.migrations',
    ],
    zip_safe=False,
    install_requires=[
        # Upper bound on Django pinned to <5 because the package hasn't been
        # validated against Django 5 routing changes (e.g. stricter
        # router-basename uniqueness). Bump explicitly when ready.
        'django>=4.2,<5.0',
        'djangorestframework>=3.14,<4.0',
        'django-simple-history>=3.0,<4.0',
    ],
    extras_require={
        'openapi': ['drf-spectacular>=0.27'],
    },
    classifiers=[
        'Environment :: Web Environment',
        'Operating System :: OS Independent',
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: GNU General Public License v3 (GPLv3)',
        'Programming Language :: Python :: 3',
        'Framework :: Django',
        'Framework :: Django :: 4.2',
    ],
)
