import pathlib
import subprocess
import tempfile
import unittest


class UpdateHttpTest(unittest.TestCase):
    def test_framing(self):
        source = pathlib.Path(__file__).resolve().parents[2] / 'packages/adjoe_security_android/src/main/cpp/update_http.cpp'
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp)
            harness = path / 'test.cpp'
            harness.write_text('''#include <string>
bool adjoe_parse_update_http(const std::string&, std::string&);
int main() {
  std::string out;
  if (!adjoe_parse_update_http("HTTP/1.1 200 OK\\r\\nContent-Length: 2\\r\\n\\r\\n{}", out) || out != "{}") return 1;
  if (adjoe_parse_update_http("HTTP/1.1 200 OK\\r\\nContent-Length: 3\\r\\n\\r\\n{}", out)) return 2;
  if (adjoe_parse_update_http("HTTP/1.1 200 OK\\r\\nContent-Length: 2\\r\\nContent-Length: 2\\r\\n\\r\\n{}", out)) return 3;
  if (adjoe_parse_update_http("HTTP/1.1 200 OK\\r\\nTransfer-Encoding: chunked\\r\\nContent-Length: 2\\r\\n\\r\\n{}", out)) return 4;
  if (adjoe_parse_update_http("HTTP/1.1 302 Found\\r\\nContent-Length: 2\\r\\n\\r\\n{}", out)) return 5;
  return 0;
}''')
            executable = path / 'test'
            subprocess.run(['c++', '-std=c++17', str(source), str(harness), '-o', str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == '__main__':
    unittest.main()
