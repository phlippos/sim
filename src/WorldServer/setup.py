from setuptools import find_packages, setup

package_name = 'WorldServer'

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
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'GridMap = WorldServer.GridMap:main', 
            'WorldNode = WorldServer.WorldNode:main',
            'ClockPublisher = WorldServer.ClockPublisher:main',
            'OdometryPublisher = WorldServer.OdometryPublisher:main',
            'TfPublisher = WorldServer.TfPublisher:main',
            'AgentStatePublisher = WorldServer.AgentStatePublisher:main',
            'PathFollower = WorldServer.PathFollower:main',
            'bringup = WorldServer.bringup:main',
            ],
    },
)
