from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'local_controller_orca'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='cihangir',
    maintainer_email='e210503069@stud.tau.edu.tr',
    description='External ORCA local controller node',
    license='Apache-2.0',
    extras_require={
        'test': ['pytest'],
    },
    entry_points={
        'console_scripts': [
            'orca_node = local_controller_orca.orca_node:main',
        ],
    },
)
