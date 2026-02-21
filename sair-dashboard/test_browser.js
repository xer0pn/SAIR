const { execSync } = require('child_process');

try {
  // Use a simple phantom script or just fetch the page and parse it
  const output = execSync('curl -s http://localhost:5173/index.tsx').toString();
  console.log('Successfully fetched index.tsx from dev server');
} catch (e) {
  console.error("Failed to fetch.");
}
