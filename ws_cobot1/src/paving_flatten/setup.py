from glob import glob

from setuptools import find_packages, setup

package_name = 'paving_flatten'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    package_data={package_name: ['*.c']},   # anneal.c: 처음 쓸 때 컴파일
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/web', glob('web/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=False,
    maintainer='yg-gulbi',
    maintainer_email='user@example.com',
    description='C-1 파트1 바닥 평탄화',
    license='MIT',
    entry_points={
        'console_scripts': [
            'force_probe = paving_flatten.force_probe:main',
            'stiffness_probe = paving_flatten.stiffness_probe:main',
            'drag_probe = paving_flatten.drag_probe:main',
            'scraper_pick = paving_flatten.scraper_pick:main',
            'drag_analyze = paving_flatten.drag_analysis:main',
            'surface_probe = paving_flatten.surface_probe:main',
            'surface_report = paving_flatten.surface_report:main',
            'diag_check = paving_flatten.diag_check:main',
            'live_view = paving_flatten.live_view:main',
            'offset_report = paving_flatten.offset_report:main',
            'roller_map = paving_flatten.roller_map:main',
            'height_map = paving_flatten.height_map:main',
            'map_check = paving_flatten.map_check:main',
            'flatten_all = paving_flatten.flatten_all:main',
        ],
    },
)
