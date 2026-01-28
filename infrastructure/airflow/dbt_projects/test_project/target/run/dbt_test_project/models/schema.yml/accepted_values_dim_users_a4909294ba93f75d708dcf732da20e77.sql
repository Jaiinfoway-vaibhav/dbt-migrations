select
      count(*) as failures,
      count(*) != 0 as should_warn,
      count(*) != 0 as should_error
    from (
      
    
    

with all_values as (

    select
        user_category as value_field,
        count(*) as n_records

    from "intellibooks"."dbt_test"."dim_users"
    group by user_category

)

select *
from all_values
where value_field not in (
    'verified_active','active_unverified','inactive','pending'
)



      
    ) dbt_internal_test