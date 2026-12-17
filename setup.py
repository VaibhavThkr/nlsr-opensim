from setuptools import setup

setup(
    name="nlsr-opensim",
    version="1.1.0",
    description="Plugin-free Python and MATLAB interface for strain-rate-dependent ligament modelling (NLSR) in OpenSim 4.x",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="Vidyasagar K E Ch, Arnab Sikidar",
    author_email="vidyasagar.ou@gmail.com",
    license="MIT",
    package_dir={"nlsr_opensim": "nlsr_python"},
    packages=["nlsr_opensim"],
    package_data={
        "nlsr_opensim": ["cpp_src/*", "bin/*"],
    },
    include_package_data=True,
    python_requires=">=3.8",
    install_requires=[
        "numpy>=1.21",
        "pandas>=1.3",
        "matplotlib>=3.4",
        "scipy>=1.7",
    ],
    extras_require={
        "dev": ["pytest>=7.0", "pytest-cov"],
    },
    entry_points={
        "console_scripts": [
            "nlsr-build-plugin=nlsr_opensim.builder:main",
        ],
    },
    classifiers=[
        "Programming Language :: Python :: 3",
        "License :: OSI Approved :: MIT License",
        "Topic :: Scientific/Engineering :: Bio-Informatics",
        "Topic :: Scientific/Engineering :: Medical Science Apps.",
    ],
)
