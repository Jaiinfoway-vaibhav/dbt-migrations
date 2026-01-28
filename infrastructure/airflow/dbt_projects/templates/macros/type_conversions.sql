-- DBT Macros for Type Conversions
-- ================================
-- These macros handle data type transformations between different databases.

{% macro mysql_to_postgres_type(mysql_type) %}
    {# Convert MySQL data types to PostgreSQL equivalents #}
    {% set type_upper = mysql_type | upper %}
    
    {% if 'TINYINT(1)' in type_upper %}
        BOOLEAN
    {% elif 'TINYINT' in type_upper %}
        SMALLINT
    {% elif 'SMALLINT' in type_upper %}
        SMALLINT
    {% elif 'MEDIUMINT' in type_upper %}
        INTEGER
    {% elif 'BIGINT' in type_upper %}
        BIGINT
    {% elif 'INT' in type_upper %}
        INTEGER
    {% elif 'FLOAT' in type_upper %}
        REAL
    {% elif 'DOUBLE' in type_upper %}
        DOUBLE PRECISION
    {% elif 'DECIMAL' in type_upper or 'NUMERIC' in type_upper %}
        {{ type_upper }}
    {% elif 'VARCHAR' in type_upper %}
        {{ type_upper }}
    {% elif 'CHAR' in type_upper %}
        {{ type_upper }}
    {% elif 'TINYTEXT' in type_upper or 'MEDIUMTEXT' in type_upper or 'LONGTEXT' in type_upper or 'TEXT' in type_upper %}
        TEXT
    {% elif 'TINYBLOB' in type_upper or 'MEDIUMBLOB' in type_upper or 'LONGBLOB' in type_upper or 'BLOB' in type_upper %}
        BYTEA
    {% elif 'DATETIME' in type_upper %}
        TIMESTAMP
    {% elif 'TIMESTAMP' in type_upper %}
        TIMESTAMP WITH TIME ZONE
    {% elif 'DATE' in type_upper %}
        DATE
    {% elif 'TIME' in type_upper %}
        TIME
    {% elif 'YEAR' in type_upper %}
        SMALLINT
    {% elif 'ENUM' in type_upper %}
        VARCHAR(255)
    {% elif 'SET' in type_upper %}
        VARCHAR(255)
    {% elif 'JSON' in type_upper %}
        JSONB
    {% elif 'BINARY' in type_upper or 'VARBINARY' in type_upper %}
        BYTEA
    {% else %}
        TEXT
    {% endif %}
{% endmacro %}


{% macro postgres_to_mysql_type(postgres_type) %}
    {# Convert PostgreSQL data types to MySQL equivalents #}
    {% set type_upper = postgres_type | upper %}
    
    {% if 'BOOLEAN' in type_upper or 'BOOL' in type_upper %}
        TINYINT(1)
    {% elif 'SMALLINT' in type_upper %}
        SMALLINT
    {% elif 'INTEGER' in type_upper or 'INT4' in type_upper %}
        INT
    {% elif 'BIGINT' in type_upper or 'INT8' in type_upper %}
        BIGINT
    {% elif 'REAL' in type_upper or 'FLOAT4' in type_upper %}
        FLOAT
    {% elif 'DOUBLE PRECISION' in type_upper or 'FLOAT8' in type_upper %}
        DOUBLE
    {% elif 'DECIMAL' in type_upper or 'NUMERIC' in type_upper %}
        {{ type_upper }}
    {% elif 'VARCHAR' in type_upper or 'CHARACTER VARYING' in type_upper %}
        {{ type_upper | replace('CHARACTER VARYING', 'VARCHAR') }}
    {% elif 'CHAR' in type_upper or 'CHARACTER' in type_upper %}
        {{ type_upper | replace('CHARACTER', 'CHAR') }}
    {% elif 'TEXT' in type_upper %}
        LONGTEXT
    {% elif 'BYTEA' in type_upper %}
        LONGBLOB
    {% elif 'TIMESTAMP WITH TIME ZONE' in type_upper or 'TIMESTAMPTZ' in type_upper %}
        DATETIME
    {% elif 'TIMESTAMP' in type_upper %}
        DATETIME
    {% elif 'DATE' in type_upper %}
        DATE
    {% elif 'TIME' in type_upper %}
        TIME
    {% elif 'JSONB' in type_upper or 'JSON' in type_upper %}
        JSON
    {% elif 'UUID' in type_upper %}
        CHAR(36)
    {% elif 'SERIAL' in type_upper %}
        INT AUTO_INCREMENT
    {% elif 'BIGSERIAL' in type_upper %}
        BIGINT AUTO_INCREMENT
    {% else %}
        TEXT
    {% endif %}
{% endmacro %}


{% macro safe_cast(column, target_type) %}
    {# Safely cast a column to a target type with NULL handling #}
    CASE 
        WHEN {{ column }} IS NULL THEN NULL
        ELSE CAST({{ column }} AS {{ target_type }})
    END
{% endmacro %}


{% macro handle_enum_to_varchar(column, enum_values) %}
    {# Convert ENUM to VARCHAR with validation #}
    CASE
        WHEN {{ column }} IN ({{ enum_values | join(', ') }}) THEN CAST({{ column }} AS VARCHAR(255))
        ELSE NULL
    END
{% endmacro %}


{% macro convert_datetime_format(column, source_format, target_format) %}
    {# Convert datetime between formats #}
    {% if target == 'postgres' %}
        TO_TIMESTAMP({{ column }}::TEXT, '{{ target_format }}')
    {% elif target == 'mysql' %}
        STR_TO_DATE({{ column }}, '{{ target_format }}')
    {% else %}
        {{ column }}
    {% endif %}
{% endmacro %}


{% macro generate_surrogate_key(columns) %}
    {# Generate a surrogate key from multiple columns #}
    {{ dbt_utils.generate_surrogate_key(columns) }}
{% endmacro %}
