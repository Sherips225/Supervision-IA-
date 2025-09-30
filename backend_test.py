import requests
import sys
import json
from datetime import datetime
import uuid

class ServerSupervisionAPITester:
    def __init__(self, base_url="https://app-creator-595.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.token = "supervision-agent-token-2024"  # Default AGENT_TOKEN
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None, auth_required=False):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if headers:
            test_headers.update(headers)
            
        if auth_required:
            test_headers['Authorization'] = f'Bearer {self.token}'

        self.tests_run += 1
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers, timeout=30)

            success = response.status_code == expected_status
            
            result = {
                "test_name": name,
                "endpoint": endpoint,
                "method": method,
                "expected_status": expected_status,
                "actual_status": response.status_code,
                "success": success,
                "response_data": None,
                "error": None
            }
            
            if success:
                self.tests_passed += 1
                print(f"✅ Passed - Status: {response.status_code}")
                try:
                    result["response_data"] = response.json()
                    if isinstance(result["response_data"], dict) and len(str(result["response_data"])) < 500:
                        print(f"   Response: {result['response_data']}")
                except:
                    result["response_data"] = response.text[:200]
            else:
                print(f"❌ Failed - Expected {expected_status}, got {response.status_code}")
                try:
                    error_data = response.json()
                    result["error"] = error_data
                    print(f"   Error: {error_data}")
                except:
                    result["error"] = response.text[:200]
                    print(f"   Error: {response.text[:200]}")

            self.test_results.append(result)
            return success, result["response_data"]

        except Exception as e:
            print(f"❌ Failed - Exception: {str(e)}")
            result = {
                "test_name": name,
                "endpoint": endpoint,
                "method": method,
                "expected_status": expected_status,
                "actual_status": "EXCEPTION",
                "success": False,
                "response_data": None,
                "error": str(e)
            }
            self.test_results.append(result)
            return False, {}

    def test_root_endpoint(self):
        """Test root API endpoint"""
        return self.run_test("Root API", "GET", "", 200)

    def test_system_stats(self):
        """Test system statistics endpoint"""
        return self.run_test("System Stats", "GET", "stats", 200)

    def test_create_server(self):
        """Test server creation"""
        server_data = {
            "name": f"test-server-{uuid.uuid4().hex[:8]}",
            "host": "192.168.1.100",
            "os_type": "linux",
            "description": "Test server for API testing",
            "username": "testuser",
            "password": "testpass"
        }
        success, response = self.run_test("Create Server", "POST", "servers", 201, data=server_data)
        return success, response

    def test_get_servers(self):
        """Test getting all servers"""
        return self.run_test("Get Servers", "GET", "servers", 200)

    def test_get_server_by_id(self, server_id):
        """Test getting specific server"""
        return self.run_test("Get Server by ID", "GET", f"servers/{server_id}", 200)

    def test_delete_server(self, server_id):
        """Test server deletion"""
        return self.run_test("Delete Server", "DELETE", f"servers/{server_id}", 200)

    def test_active_agents(self):
        """Test getting active agents"""
        return self.run_test("Get Active Agents", "GET", "agents/active", 200)

    def test_agent_data_submission(self):
        """Test agent data submission (requires auth)"""
        agent_data = {
            "agent_id": f"test-agent-{uuid.uuid4().hex[:8]}",
            "server_name": "test-server",
            "hostname": "test-host",
            "os_info": {
                "platform": "Linux",
                "version": "Ubuntu 20.04",
                "architecture": "x86_64"
            },
            "metrics": {
                "cpu_usage": 45.2,
                "memory_usage": 67.8,
                "disk_usage": 23.1,
                "network_io": {"bytes_sent": 1024, "bytes_recv": 2048}
            },
            "logs": [
                {
                    "timestamp": datetime.now().isoformat(),
                    "level": "INFO",
                    "message": "Test log entry for API testing",
                    "source": "test-application"
                },
                {
                    "timestamp": datetime.now().isoformat(),
                    "level": "WARNING", 
                    "message": "Test warning message",
                    "source": "system"
                }
            ]
        }
        return self.run_test("Submit Agent Data", "POST", "agents/data", 200, 
                           data=agent_data, auth_required=True)

    def test_log_analysis(self):
        """Test AI log analysis"""
        analysis_request = {
            "server_ids": [],
            "analysis_type": "security",
            "time_range": "last_hour",
            "custom_prompt": "Focus on any suspicious activities or security concerns"
        }
        return self.run_test("AI Log Analysis", "POST", "analysis/logs", 201, data=analysis_request)

    def test_get_analysis_results(self):
        """Test getting analysis results"""
        return self.run_test("Get Analysis Results", "GET", "analysis/results", 200)

    def test_comprehensive_scan(self):
        """Test comprehensive server scan"""
        return self.run_test("Comprehensive Scan", "GET", "scan", 200)

    def test_generate_report(self):
        """Test HTML report generation"""
        return self.run_test("Generate Report", "GET", "report", 200)

    def run_all_tests(self):
        """Run all API tests in sequence"""
        print("🚀 Starting Server Supervision Platform API Tests")
        print(f"   Base URL: {self.base_url}")
        print(f"   API URL: {self.api_url}")
        print("=" * 60)

        # Test basic endpoints
        self.test_root_endpoint()
        self.test_system_stats()
        
        # Test server management
        server_success, server_data = self.test_create_server()
        server_id = None
        if server_success and server_data:
            server_id = server_data.get('id')
            
        self.test_get_servers()
        
        if server_id:
            self.test_get_server_by_id(server_id)
        
        # Test agent endpoints
        self.test_active_agents()
        self.test_agent_data_submission()
        
        # Test AI analysis (might fail if no data)
        self.test_log_analysis()
        self.test_get_analysis_results()
        
        # Test scan and report
        self.test_comprehensive_scan()
        self.test_generate_report()
        
        # Clean up - delete test server
        if server_id:
            self.test_delete_server(server_id)

        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Test Summary:")
        print(f"   Tests Run: {self.tests_run}")
        print(f"   Tests Passed: {self.tests_passed}")
        print(f"   Success Rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        # Print failed tests
        failed_tests = [t for t in self.test_results if not t['success']]
        if failed_tests:
            print(f"\n❌ Failed Tests ({len(failed_tests)}):")
            for test in failed_tests:
                print(f"   - {test['test_name']}: {test['actual_status']} (expected {test['expected_status']})")
                if test['error']:
                    print(f"     Error: {test['error']}")
        
        return self.tests_passed == self.tests_run

def main():
    tester = ServerSupervisionAPITester()
    success = tester.run_all_tests()
    
    # Save detailed results
    with open('/app/backend_test_results.json', 'w') as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "total_tests": tester.tests_run,
            "passed_tests": tester.tests_passed,
            "success_rate": (tester.tests_passed/tester.tests_run)*100 if tester.tests_run > 0 else 0,
            "test_results": tester.test_results
        }, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())