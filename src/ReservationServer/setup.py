from setuptools import find_packages, setup

package_name = 'reservation_server'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='cihangir',
    maintainer_email='cihangir@todo.todo',
    description='Reservation server for multi-agent warehouse simulation',
    license='Apache-2.0',
    extras_require={
        'test': ['pytest'],
    },
    entry_points={
        'console_scripts': [
            'reservation_node = reservation_server.reservation_node:main',
        ],
    },
)
