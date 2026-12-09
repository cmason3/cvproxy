## CHANGELOG

### 1.6.5 - December 9, 2026
- Updated copyright notices in preparation for 2027
- Dropped support for Python 3.10
- Updated to work with PyAVD 6.5.x

### 1.6.4 - October 6, 2026
- Updated to work with PyAVD 6.4.x

### 1.6.3 - July 10, 2026
- Updated to work with PyAVD 6.3.x

### 1.6.2 - June 16, 2026
- Updated to work with PyAVD 6.2.x
- Version is now aligned with PyAVD major and minor version as it needs to be tightly coupled

### 1.0.8 - June 15, 2026
- Updated to work with PyAVD 6.1.x

### 1.0.7 - March 14, 2026
- Workspaces are only deleted if `cv_delete_workspace` and their state is `submitted`

### 1.0.6 - February 17, 2026
- Fixed issue with ANSI regular expression

### 1.0.5 - February 17, 2026
- Added support for `-logfile`

### 1.0.4 - January 15, 2026
- Allow empty device tags

### 1.0.3 - January 15, 2026
- Added support for deploying device tags

### 1.0.2 - January 11, 2026
- Forgot to import Python module `re`

### 1.0.1 - January 11, 2026
- Rewrote the logging and error handling aspects of `http.server` as the defaults are garbage
- We now omit the timestamp and version banner when running under systemd
- Fixed an issue if an exception occurs during JSON decoding
- Updated `__main__.py` to use the process name

### 1.0.0 - January 9, 2026
- Initial release


[1.6.5]: https://github.com/cmason3/cvproxy/compare/1.6.4...1.6.5
[1.6.4]: https://github.com/cmason3/cvproxy/compare/1.6.3...1.6.4
[1.6.3]: https://github.com/cmason3/cvproxy/compare/1.6.2...1.6.3
[1.6.2]: https://github.com/cmason3/cvproxy/compare/1.0.8...1.6.2
[1.0.8]: https://github.com/cmason3/cvproxy/compare/1.0.7...1.0.8
[1.0.7]: https://github.com/cmason3/cvproxy/compare/1.0.6...1.0.7
[1.0.6]: https://github.com/cmason3/cvproxy/compare/1.0.5...1.0.6
[1.0.5]: https://github.com/cmason3/cvproxy/compare/1.0.4...1.0.5
[1.0.4]: https://github.com/cmason3/cvproxy/compare/1.0.3...1.0.4
[1.0.3]: https://github.com/cmason3/cvproxy/compare/1.0.2...1.0.3
[1.0.2]: https://github.com/cmason3/cvproxy/compare/1.0.1...1.0.2
[1.0.1]: https://github.com/cmason3/cvproxy/compare/1.0.0...1.0.1
