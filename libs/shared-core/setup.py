from setuptools import setup, find_packages

setup(
    name="shared-core",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "pydantic>=2.0",
        "pyjwt>=2.8",
        "cryptography>=41.0",
        "passlib[bcrypt]>=1.7",
        "sqlalchemy>=2.0",
        "psycopg2-binary>=2.9"
    ]
)
