-- DBT Macros for Data Quality Checks
-- ===================================
-- These macros provide data quality validation during migrations.

{% macro test_row_count_match(source_relation, target_relation) %}
    {# Test that row counts match between source and target #}
    WITH source_count AS (
        SELECT COUNT(*) as cnt FROM {{ source_relation }}
    ),
    target_count AS (
        SELECT COUNT(*) as cnt FROM {{ target_relation }}
    )
    SELECT 
        source_count.cnt as source_rows,
        target_count.cnt as target_rows,
        source_count.cnt - target_count.cnt as difference
    FROM source_count, target_count
    WHERE source_count.cnt != target_count.cnt
{% endmacro %}


{% macro test_column_values_match(source_relation, target_relation, column_name, key_column) %}
    {# Test that column values match between source and target #}
    SELECT 
        s.{{ key_column }} as source_key,
        s.{{ column_name }} as source_value,
        t.{{ column_name }} as target_value
    FROM {{ source_relation }} s
    LEFT JOIN {{ target_relation }} t ON s.{{ key_column }} = t.{{ key_column }}
    WHERE s.{{ column_name }} != t.{{ column_name }}
       OR (s.{{ column_name }} IS NULL AND t.{{ column_name }} IS NOT NULL)
       OR (s.{{ column_name }} IS NOT NULL AND t.{{ column_name }} IS NULL)
{% endmacro %}


{% macro test_unique_combination(relation, columns) %}
    {# Test that a combination of columns is unique #}
    SELECT 
        {{ columns | join(', ') }},
        COUNT(*) as occurrence_count
    FROM {{ relation }}
    GROUP BY {{ columns | join(', ') }}
    HAVING COUNT(*) > 1
{% endmacro %}


{% macro test_null_percentage(relation, column_name, max_null_percent=0) %}
    {# Test that null percentage is within acceptable limits #}
    WITH stats AS (
        SELECT 
            COUNT(*) as total_rows,
            COUNT({{ column_name }}) as non_null_rows,
            COUNT(*) - COUNT({{ column_name }}) as null_rows
        FROM {{ relation }}
    )
    SELECT 
        total_rows,
        null_rows,
        ROUND(100.0 * null_rows / NULLIF(total_rows, 0), 2) as null_percentage
    FROM stats
    WHERE 100.0 * null_rows / NULLIF(total_rows, 0) > {{ max_null_percent }}
{% endmacro %}


{% macro test_data_freshness(relation, timestamp_column, max_hours=24) %}
    {# Test that data is fresh (within specified hours) #}
    SELECT 
        MAX({{ timestamp_column }}) as latest_record,
        CURRENT_TIMESTAMP as check_time,
        EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX({{ timestamp_column }}))) / 3600 as hours_since_update
    FROM {{ relation }}
    HAVING EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX({{ timestamp_column }}))) / 3600 > {{ max_hours }}
{% endmacro %}


{% macro test_referential_integrity(child_relation, child_column, parent_relation, parent_column) %}
    {# Test referential integrity between tables #}
    SELECT 
        c.{{ child_column }} as orphan_key
    FROM {{ child_relation }} c
    LEFT JOIN {{ parent_relation }} p ON c.{{ child_column }} = p.{{ parent_column }}
    WHERE c.{{ child_column }} IS NOT NULL
      AND p.{{ parent_column }} IS NULL
{% endmacro %}


{% macro generate_data_profile(relation) %}
    {# Generate a data profile for a relation #}
    {% set columns = adapter.get_columns_in_relation(relation) %}
    
    {% for column in columns %}
    SELECT 
        '{{ column.name }}' as column_name,
        '{{ column.dtype }}' as data_type,
        COUNT(*) as total_rows,
        COUNT({{ column.name }}) as non_null_count,
        COUNT(*) - COUNT({{ column.name }}) as null_count,
        COUNT(DISTINCT {{ column.name }}) as distinct_count
    FROM {{ relation }}
    {% if not loop.last %}UNION ALL{% endif %}
    {% endfor %}
{% endmacro %}


{% macro log_migration_metrics(migration_id, table_name, metric_name, metric_value) %}
    {# Log migration metrics for monitoring #}
    INSERT INTO migration_metrics (
        migration_id,
        table_name,
        metric_name,
        metric_value,
        recorded_at
    ) VALUES (
        '{{ migration_id }}',
        '{{ table_name }}',
        '{{ metric_name }}',
        {{ metric_value }},
        CURRENT_TIMESTAMP
    )
{% endmacro %}
