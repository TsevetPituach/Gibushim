INSERT INTO "public"."assessments" ("group_number", "chest_number", "assessor_name", "assesor_grade", "text")
VALUES
  (101, 555, 'John', 95, 'Great'),
  (102, 777, 'Alice', 88, 'Good potential') ON CONFLICT ("group_number", "chest_number") DO UPDATE SET
  "assessor_name" = EXCLUDED."assessor_name",
  "assesor_grade" = EXCLUDED."assesor_grade",
  "text" = EXCLUDED."text";
