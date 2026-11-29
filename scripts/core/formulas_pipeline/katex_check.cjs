const katex = require('katex');
let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', chunk => { input += chunk; });
process.stdin.on('end', () => {
  try {
    katex.renderToString(JSON.parse(input), { throwOnError: true, strict: 'error', trust: false });
  } catch (error) {
    console.error(String(error));
    process.exitCode = 1;
  }
});
