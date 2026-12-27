/** Run existing fake-DOM checks with Node.js; browser layout is outside this scope. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const repositoryRoot = path.resolve(__dirname, '..');
const testSource = fs.readFileSync(path.join(__dirname, 'dashboard_logic_test.js'), 'utf8');
const applicationSource = fs.readFileSync(path.join(repositoryRoot, 'dashboard/app.js'), 'utf8');
const testContext = vm.createContext({ applicationSource });

vm.runInContext(`${testSource}\nrunDashboardLogicTests(applicationSource)`, testContext)
  .then((result) => {
    if (!Number.isInteger(result.checks) || result.checks <= 0) {
      throw new Error('No frontend assertions executed');
    }
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  })
  .catch((error) => {
    process.stderr.write(`${error.stack || error}\n`);
    process.exitCode = 1;
  });
