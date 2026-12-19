SELECT count(*) AS passenger_count
FROM (
    SELECT "Class".class AS pclass,
           "Sex".sex AS sex,
           nullif("EmbarkTown".embark_town, '') AS embarked,
           "Observation".age AS age,
           CASE
               WHEN ("Observation".age < 18) THEN 'child'
               WHEN ("Observation".age < 60) THEN 'adult'
               WHEN ("Observation".age >= 60) THEN 'senior'
           END AS age_group,
           "Observation".survived AS survived,
           "Observation".fare AS fare
    FROM "Observation"
    LEFT OUTER JOIN "Class" ON "Observation".class_id = "Class".class_id
    LEFT OUTER JOIN "Sex" ON "Observation".sex_id = "Sex".sex_id
    LEFT OUTER JOIN "EmbarkTown" ON "Observation".embark_town_id = "EmbarkTown".embark_town_id
) AS passengers
WHERE passengers.embarked IN ('Cherbourg') OR passengers.embarked IS NULL
