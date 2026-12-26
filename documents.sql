INSERT INTO documents (doc_id, source, title, body, report_count)
SELECT report_id, 'crashes',
       concat_ws(', ', concat_ws(' ', company, 'crash report'), nullif(concat_ws(' ', model_year, make, model), ''),
                 city, state, to_char(incident_month, 'FMMonth YYYY')),
       narrative, 1
FROM crashes WHERE narrative_status IN ('readable', 'partial')
UNION ALL
SELECT complaint_id, 'complaints', concat_ws(' ', 'Owner complaint,', model_year, make, model), description, 1
FROM complaints
UNION ALL
SELECT recall_id, 'recalls', company || ' recall, ' || recall_type, concat_ws(' ', defect, consequence, remedy), 1
FROM recalls
UNION ALL
SELECT min(row_id), 'disengagements', company || ' disengagement in California testing', description, count(*)
FROM disengagements WHERE description <> '' GROUP BY company, description;

INSERT INTO word_counts SELECT word, ndoc FROM ts_stat('SELECT words FROM documents');
