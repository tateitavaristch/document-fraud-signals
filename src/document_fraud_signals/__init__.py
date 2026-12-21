"""document-fraud-signals: sinais defensivos de inconsistência documental."""

from .engine import analyze, cpf_check_digits_valid, mrz_check_digit
from .filemeta import analyze_file, inspect_file

__version__ = "0.1.0"
__all__ = ["analyze", "analyze_file", "inspect_file",
           "cpf_check_digits_valid", "mrz_check_digit", "__version__"]
