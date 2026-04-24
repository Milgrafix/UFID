import http.server
import socketserver
import json
import os
import urllib.parse
from database import *

PORT = 8000
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend')

class UFIPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def send_json_response(self, status, data):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data).encode('utf-8'))

    def get_auth_user(self):
        auth_header = self.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return None
        token = auth_header.split(' ')[1]
        return get_user_by_token(token)

    def do_GET(self):
        if self.path.startswith('/api/'):
            parsed_path = urllib.parse.urlparse(self.path)
            
            if parsed_path.path == '/api/wallets':
                user = self.get_auth_user()
                if not user:
                    return self.send_json_response(401, {'error': 'Unauthorized'})
                wallets = get_wallets(user['id'])
                return self.send_json_response(200, {'wallets': wallets})
                
            elif parsed_path.path == '/api/history':
                user = self.get_auth_user()
                if not user:
                    return self.send_json_response(401, {'error': 'Unauthorized'})
                history = get_history(user['id'])
                return self.send_json_response(200, {'history': history})
                
            elif parsed_path.path == '/api/me':
                user = self.get_auth_user()
                if not user:
                    return self.send_json_response(401, {'error': 'Unauthorized'})
                return self.send_json_response(200, {'user': user})

            return self.send_json_response(404, {'error': 'Not found'})
        else:
            # Serve static files for PWA (fallback to index.html for SPA routing)
            path = self.translate_path(self.path)
            if not os.path.exists(path) and not '.' in self.path:
                self.path = '/index.html'
            return super().do_GET()

    def do_POST(self):
        if self.path.startswith('/api/'):
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode('utf-8'))
            except json.JSONDecodeError:
                return self.send_json_response(400, {'error': 'Invalid JSON'})

            if self.path == '/api/register':
                phone = data.get('phone')
                name = data.get('name')
                password = data.get('password')
                if not phone or not name or not password:
                    return self.send_json_response(400, {'error': 'Missing fields'})
                
                if create_user(phone, name, password):
                    return self.send_json_response(201, {'message': 'User created'})
                else:
                    return self.send_json_response(400, {'error': 'Phone number already exists'})

            elif self.path == '/api/login':
                phone = data.get('phone')
                password = data.get('password')
                token = login_user(phone, password)
                if token:
                    return self.send_json_response(200, {'token': token})
                else:
                    return self.send_json_response(401, {'error': 'Invalid credentials'})

            elif self.path == '/api/transfer':
                user = self.get_auth_user()
                if not user:
                    return self.send_json_response(401, {'error': 'Unauthorized'})
                
                from_network = data.get('from_network')
                to_network = data.get('to_network')
                recipient_phone = data.get('recipient_phone')
                amount = float(data.get('amount', 0))
                
                success, msg = process_transfer(user['id'], from_network, to_network, recipient_phone, amount)
                if success:
                    return self.send_json_response(200, {'message': msg})
                else:
                    return self.send_json_response(400, {'error': msg})

            return self.send_json_response(404, {'error': 'Not found'})
        else:
            self.send_response(405)
            self.end_headers()

if __name__ == "__main__":
    # Ensure frontend directory exists
    os.makedirs(FRONTEND_DIR, exist_ok=True)
    
    with socketserver.TCPServer(("", PORT), UFIPRequestHandler) as httpd:
        print(f"Serving UFIP Platform at http://localhost:{PORT}")
        httpd.serve_forever()
