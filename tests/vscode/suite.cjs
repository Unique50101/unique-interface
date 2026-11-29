const vscode = require('vscode');
const path = require('node:path');
const assert = require('node:assert/strict');
exports.run = async () => {
 const notebookPath = path.resolve(__dirname,'../../examples/Advanced.ipynb');
 const document = await vscode.workspace.openNotebookDocument(vscode.Uri.file(notebookPath));
 const editor = await vscode.window.showNotebookDocument(document);
 assert.equal(editor.notebook.uri.fsPath,notebookPath);
 // Execute the notebook from an actual VS Code task using the CI Python kernel.
 const task = new vscode.Task({type:'unique-notebook'},vscode.TaskScope.Workspace,'Execute Unique notebook','Unique',
  new vscode.ProcessExecution(process.env.UI_PYTHON,[path.resolve(__dirname,'../run_notebook.py'),notebookPath]));
 const completed = new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{subscription.dispose();reject(Error('VS Code task timed out'))},180000);
  const subscription=vscode.tasks.onDidEndTaskProcess(e=>{if(e.execution.task.name===task.name){clearTimeout(timer);subscription.dispose();resolve(e.exitCode)}});
 });
 await vscode.tasks.executeTask(task);
 assert.equal(await completed,0);
};
