# test_echo_backend.py is a standalone script (it runs its checks on import and
# exits), so pytest must not collect it. Run it with: py tests/test_echo_backend.py
collect_ignore = ["test_echo_backend.py"]