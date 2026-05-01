from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'warehouse_bringup'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'),
            glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'),
            glob('config/*.yaml')),
        (os.path.join('share', package_name, 'rviz'),
            glob('rviz/*.rviz')),
        (os.path.join('share', package_name, 'scripts'),
            glob('scripts/*.sh')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='cihangir',
    maintainer_email='e210503069@stud.tau.edu.tr',
    description='Bringup launch files for the warehouse simulation',
    license='Apache-2.0',
    extras_require={
        'test': ['pytest'],
    },
    entry_points={
        'console_scripts': [
            'scenario_runner = warehouse_bringup.scenario_runner:main',
            'kpi_accumulator = warehouse_bringup.kpi_accumulator_node:main',
            'deadlock_detector = warehouse_bringup.deadlock_detector:main',
        ],
    },
)
