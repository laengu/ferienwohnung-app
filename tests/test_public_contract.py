"""Dependency-free regression checks for the public data contract in v3.9."""
import ast
import datetime
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

class ContractTest(unittest.TestCase):
 def test_public_endpoint_never_selects_private_columns(self):
  source=(ROOT/'app.py').read_text()
  node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='public_availability')
  sql=' '.join(c.value for c in ast.walk(node) if isinstance(c,ast.Constant) and isinstance(c.value,str))
  self.assertIn('SELECT arrival,departure FROM bookings',sql)
  for private in ('guest_name','cleaning','user_id','created_at','booker','username'):
   self.assertNotIn(private,sql)
  self.assertIn("jsonify(occupied=",source)

 def test_calendar_guest_mode_never_reads_details(self):
  js=(ROOT/'static/app.js').read_text()
  # The public calendar uses the same dynamic date-range loader, but it
  # must never retrieve private bookings or display booking details.
  self.assertIn("const endpoint=me?'/bookings':'/availability'",js)
  self.assertIn('api(`${endpoint}?start=${a}&end=${b}`)',js)
  self.assertIn('return me?data.bookings:data.occupied.map',js)
  self.assertIn("if(!me||b.public)return",js)
  self.assertIn("bar.textContent=me?(b.guest_name||b.booker):'Gebucht'",js)
  self.assertIn("$('#detailCleaningRead').hidden=canEdit",js)
  self.assertIn("let canEdit=me.id===b.user_id",js)

 def test_server_restricts_cleaning_to_creator(self):
  source=(ROOT/'app.py').read_text()
  target=source.split("def update_booking(u,booking_id):",1)[1].split("@app.get('/api/users')",1)[0]
  self.assertIn('AND user_id=%s RETURNING id',target)
  self.assertNotIn('u[\'is_admin\']',target)

if __name__=='__main__':unittest.main()
