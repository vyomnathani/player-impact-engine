def test_new_modules_import_and_matplotlib_present():
    import matplotlib  # noqa: F401
    from mri import career_totals, plots  # noqa: F401
    assert hasattr(career_totals, "__doc__")
    assert hasattr(plots, "__doc__")
