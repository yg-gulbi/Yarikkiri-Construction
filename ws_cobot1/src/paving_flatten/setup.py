from glob import glob

from setuptools import find_packages, setup

package_name = 'paving_flatten'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', glob('config/*.yaml')),
        ('share/' + package_name + '/web', glob('web/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='yg-gulbi',
    maintainer_email='user@example.com',
    description='C-1 파트1 바닥 평탄화',
    license='MIT',
    entry_points={
        'console_scripts': [
            'force_probe = paving_flatten.force_probe:main',
            'flatten_node = paving_flatten.flatten_node:main',
            'web_server = paving_flatten.web_server:main',
            'stiffness_probe = paving_flatten.stiffness_probe:main',
            'drag_probe = paving_flatten.drag_probe:main',
            'scraper_pick = paving_flatten.scraper_pick:main',
            'drag_analyze = paving_flatten.drag_analysis:main',
            'surface_probe = paving_flatten.surface_probe:main',
            'surface_report = paving_flatten.surface_report:main',
            'diag_check = paving_flatten.diag_check:main',
            'live_view = paving_flatten.live_view:main',
            'offset_report = paving_flatten.offset_report:main',
        ],
    },
)
