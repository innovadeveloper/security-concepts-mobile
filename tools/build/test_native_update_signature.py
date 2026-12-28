"""Host test for the native Ed25519 verifier using locally generated keys."""
import ctypes
import base64
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]


class NativeUpdateSignatureTest(unittest.TestCase):
    def test_signed_bytes_and_wrong_key(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            library = root / 'verify.dylib'
            wrapper = root / 'wrapper.cpp'
            wrapper.write_text('#include <string>\n'
                               'bool adjoe_parse_update_http(const std::string&, std::string&);\n'
                               'extern "C" int adjoe_verify_update_signature(const unsigned char*, unsigned long, const unsigned char*, unsigned long, const char*);\n'
                               'extern "C" int adjoe_verify_update_envelope(const char*, unsigned long, const char*, unsigned char*, unsigned long, unsigned long*);\n'
                               'extern "C" int test_verify(const unsigned char* p, unsigned long n, const unsigned char* s, unsigned long m, const char* k) '
                               '{ return adjoe_verify_update_signature(p,n,s,m,k); }\n'
                               'extern "C" int test_envelope(const char* p, unsigned long n, const char* k, unsigned char* o, unsigned long c, unsigned long* l) '
                               '{ return adjoe_verify_update_envelope(p,n,k,o,c,l); }\n'
                               'extern "C" int test_http_envelope(const char* p, unsigned long n, const char* k, unsigned char* o, unsigned long c, unsigned long* l) '
                               '{ std::string body; return adjoe_parse_update_http(std::string(p,n),body) && adjoe_verify_update_envelope(body.data(),body.size(),k,o,c,l); }\n')
            subprocess.run(['c++', '-std=c++17', '-dynamiclib', '-I/opt/homebrew/opt/openssl@3/include',
                            str(ROOT / 'packages/adjoe_security_android/src/main/cpp/signed_update.cpp'),
                            str(ROOT / 'packages/adjoe_security_android/src/main/cpp/update_http.cpp'),
                            str(wrapper), '-L/opt/homebrew/opt/openssl@3/lib', '-lcrypto', '-o', str(library)], check=True)
            key, public = root / 'key.pem', root / 'public.pem'
            subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl', 'genpkey', '-algorithm', 'ED25519', '-out', str(key)], check=True)
            subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl', 'pkey', '-in', str(key), '-pubout', '-out', str(public)], check=True)
            payload, signature = root / 'payload', root / 'sig'
            payload.write_bytes(b'signed policy version 1\n')
            subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl', 'pkeyutl', '-sign', '-rawin', '-inkey', str(key),
                            '-in', str(payload), '-out', str(signature)], check=True)
            shared = ctypes.CDLL(str(library))
            verify = shared.test_verify
            verify.argtypes = [ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p]
            body, sig, pem = payload.read_bytes(), signature.read_bytes(), public.read_bytes()
            self.assertEqual(verify(body, len(body), sig, len(sig), pem), 1)
            changed = body + b'!'
            self.assertEqual(verify(changed, len(changed), sig, len(sig), pem), 0)
            self.assertEqual(verify(body, len(body), sig[:-1], len(sig)-1, pem), 0)
            other_key, other_public = root / 'other-key.pem', root / 'other-public.pem'
            subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl', 'genpkey', '-algorithm', 'ED25519', '-out', str(other_key)], check=True)
            subprocess.run(['/opt/homebrew/opt/openssl@3/bin/openssl', 'pkey', '-in', str(other_key), '-pubout', '-out', str(other_public)], check=True)
            self.assertEqual(verify(body, len(body), sig, len(sig), other_public.read_bytes()), 0)
            self.assertEqual(verify(b'', 0, sig, len(sig), pem), 0)
            envelope = json.dumps({'schemaVersion': 1, 'payloadBase64': base64.b64encode(body).decode(),
                                   'signatureBase64': base64.b64encode(sig).decode()}, separators=(',', ':')).encode()
            extract = shared.test_envelope
            extract.argtypes = [ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_void_p,
                                ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
            result, size = ctypes.create_string_buffer(1024), ctypes.c_ulong()
            self.assertEqual(extract(envelope, len(envelope), pem, result, len(result), ctypes.byref(size)), 1)
            self.assertEqual(result.raw[:size.value], body)
            tampered = envelope.replace(base64.b64encode(sig), base64.b64encode(b'X' * 64))
            self.assertEqual(extract(tampered, len(tampered), pem, result, len(result), ctypes.byref(size)), 0)
            combined = shared.test_http_envelope
            combined.argtypes = extract.argtypes
            response = b'HTTP/1.1 200 OK\r\nContent-Length: ' + str(len(envelope)).encode() + b'\r\n\r\n' + envelope
            self.assertEqual(combined(response, len(response), pem, result, len(result), ctypes.byref(size)), 1)
            self.assertEqual(result.raw[:size.value], body)
            self.assertEqual(combined(response[:-1], len(response)-1, pem, result, len(result), ctypes.byref(size)), 0)
            bad_response = b'HTTP/1.1 200 OK\r\nContent-Length: ' + str(len(tampered)).encode() + b'\r\n\r\n' + tampered
            self.assertEqual(combined(bad_response, len(bad_response), pem, result, len(result), ctypes.byref(size)), 0)
