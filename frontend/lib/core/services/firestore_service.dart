import 'package:cloud_firestore/cloud_firestore.dart';

/// Direct Cloud Firestore service for complaints and electricity subsidy schemes.
class FirestoreService {
  FirestoreService._();
  static final FirestoreService instance = FirestoreService._();

  FirebaseFirestore get _db => FirebaseFirestore.instance;

  CollectionReference<Map<String, dynamic>> get complaintsRef =>
      _db.collection('complaints');

  CollectionReference<Map<String, dynamic>> get schemesRef =>
      _db.collection('schemes');

  Stream<QuerySnapshot<Map<String, dynamic>>> streamCitizenComplaints(
      String uid) {
    return complaintsRef.where('reporter_id', isEqualTo: uid).snapshots();
  }

  Stream<QuerySnapshot<Map<String, dynamic>>> streamOperatorComplaints(
      String uid) {
    return complaintsRef
        .where('assigned_operator_id', isEqualTo: uid)
        .snapshots();
  }

  Stream<QuerySnapshot<Map<String, dynamic>>> streamActiveSchemes() {
    return schemesRef.where('is_active', isEqualTo: true).snapshots();
  }

  Future<DocumentReference<Map<String, dynamic>>> createComplaint({
    required String reporterId,
    required String complaintNumber,
    required String title,
    required String description,
    required String locality,
    String? landmark,
    double? latitude,
    double? longitude,
    String priority = 'medium',
  }) async {
    final now = FieldValue.serverTimestamp();
    return complaintsRef.add({
      'complaint_number': complaintNumber,
      'title': title,
      'description': description,
      'locality': locality,
      'landmark': landmark,
      'latitude': latitude,
      'longitude': longitude,
      'status': 'pending',
      'priority': priority,
      'reporter_id': reporterId,
      'assigned_operator_id': null,
      'created_at': now,
      'updated_at': now,
      'resolved_at': null,
      'estimated_restoration': null,
      'resolution_notes': null,
    });
  }
}
