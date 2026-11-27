"""
Verification script for ReuniteAI Flask application.
"""
import os
import unittest
from app import app, init_db, compute_and_save_matches, get_db_connection

class ReuniteAITestCase(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()
        init_db()
        compute_and_save_matches()

    def test_database_initialization(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM Missing_Persons")
        count = cursor.fetchone()[0]
        self.assertGreaterEqual(count, 4, "Initial sample records should be seeded")
        
        cursor.execute("SELECT COUNT(*) FROM Matches")
        match_count = cursor.fetchone()[0]
        self.assertGreaterEqual(match_count, 1, "Matches should be computed")
        conn.close()

    def test_routes(self):
        # 1. Home page
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Reunite', response.data)

        # 2. Missing person page
        response = self.client.get('/missing')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Report Missing Person', response.data)

        # 3. Found person page
        response = self.client.get('/found')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Register Found Person', response.data)

        # 4. Records page
        response = self.client.get('/records')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Anjali Kumar', response.data)
        self.assertIn(b'Anjaly Kumar', response.data)

        # 5. Matches page
        response = self.client.get('/matches')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'AI Name Matching', response.data)
        self.assertIn(b'Anjali Kumar', response.data)
        self.assertIn(b'Anjaly Kumar', response.data)

    def test_add_missing_and_found(self):
        # Test adding a new missing person with instant match button
        instant_check = self.client.post('/missing', data={
            'action': 'instant_match',
            'name': 'Anjaly',
            'location': 'Wayanad'
        })
        self.assertEqual(instant_check.status_code, 200)
        self.assertIn(b'Instant Match Results', instant_check.data)
        self.assertIn(b'Anjaly Kumar', instant_check.data)

        # Test adding a new missing person with save action
        post_missing = self.client.post('/missing', data={
            'action': 'save',
            'name': 'Pooja Hegde',
            'age': '28',
            'gender': 'Female',
            'location': 'Shimla, Himachal Pradesh',
            'reported_by': 'Amit'
        }, follow_redirects=True)
        self.assertEqual(post_missing.status_code, 200)

        # Test adding a slightly misspelled found person
        post_found = self.client.post('/found', data={
            'name': 'Puja Hegde',
            'age': '28',
            'gender': 'Female',
            'shelter_name': 'Himachal Relief Camp',
            'shelter_location': 'Shimla, Himachal Pradesh',
            'reported_by': 'Desk Officer'
        }, follow_redirects=True)
        self.assertEqual(post_found.status_code, 200)

        # Check search by user entered name
        search_response = self.client.get('/matches?search_name=Pooja')
        self.assertEqual(search_response.status_code, 200)
        self.assertIn(b'Pooja Hegde', search_response.data)
        self.assertIn(b'Puja Hegde', search_response.data)

        # Check records page has View Matched Person buttons
        records_resp = self.client.get('/records')
        self.assertIn(b'View Matched Person', records_resp.data)

if __name__ == '__main__':
    unittest.main()
