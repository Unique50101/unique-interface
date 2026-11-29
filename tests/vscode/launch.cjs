const path = require('node:path');
const {runTests}=require('@vscode/test-electron');
runTests({extensionDevelopmentPath:__dirname,extensionTestsPath:path.join(__dirname,'suite.cjs'),
 launchArgs:[path.resolve(__dirname,'../..'),'--disable-gpu','--no-sandbox','--disable-workspace-trust']})
 .catch(error=>{console.error(error);process.exitCode=1});
