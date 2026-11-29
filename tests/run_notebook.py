"""Execute the checked-in notebook in a fresh Jupyter kernel."""
import sys
import nbformat
from nbclient import NotebookClient

notebook=nbformat.read(sys.argv[1],as_version=4)
NotebookClient(notebook,kernel_name="python3",timeout=180).execute()
print("Jupyter executed",sum(c.cell_type=="code" for c in notebook.cells),"code cells.")
