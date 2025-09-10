  #	Generate a QR token (Phase 1, teacher side)
  	Run this in a terminal (with backend running):

  		curl -s -X POST http://localhost:8000/teacher/generate_qr \
  -H "Content-Type: application/json" \
  -d '{"session_id":"math101","phase":1}'
  
  *) What this does:

	1)Calls your backend endpoint /teacher/generate_qr.
	2)Tells backend: “create a Phase 1 token for session math101”.
	3)Backend generates a random UUID token valid for 1 minute.
	4)Saves it in Firestore (so later validation works).
	5)Returns JSON with the token and expiry time.

 
  # Simulate student scanning Phase 1 token
  	Run:

  		curl -X POST http://localhost:8000/student/scan_qr \
  -H "Content-Type: application/json" \
  -d '{"session_id":"math101","token":"<PASTE_PHASE1_TOKEN>","student_uid":"student1"}'

  
  # Generate Phase 2 token (teacher side)
  	second QR (Phase 2). Run:

  		curl -s -X POST http://localhost:8000/teacher/generate_qr \
  -H "Content-Type: application/json" \
  -d '{"session_id":"math101","phase":2}'
  

  # Simulate student scanning Phase 2 token
  	Run:

  		curl -X POST http://localhost:8000/student/scan_qr \
  -H "Content-Type: application/json" \
  -d '{"session_id":"math101","token":"<PASTE_PHASE2_TOKEN>","student_uid":"student1"}'


  	*)Summary

		1)Teacher generates Phase 1 token → students scan → backend records Phase 1 (locks scanner).
		2)Teacher generates Phase 2 token → students scan → backend validates Phase 1 exists → marks attendance complete → unlocks scanner.


