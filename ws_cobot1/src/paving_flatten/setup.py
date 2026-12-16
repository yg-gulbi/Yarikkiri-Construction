from glob import glob

from setuptools import find_packages, setup

package_name = 'paving_flatten'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    package_data={package_name: ['*.c', '*.npz']},
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=False,
    maintainer='yg-gulbi',
    maintainer_email='user@example.com',
    description='C-1 파트1 바닥 평탄화',
    license='MIT',
    entry_points={
        'console_scripts': [
            'scraper_pick = paving_flatten.scraper_pick:main',
            'surface_probe = paving_flatten.surface_probe:main',
            'drag_probe = paving_flatten.drag_probe:main',
        ],
    },
)
