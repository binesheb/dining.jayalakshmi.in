\set ON_ERROR_STOP on
BEGIN;
INSERT INTO dining_vendor.organizations(id,display_name) VALUES ('00000000-0000-0000-0000-000000000001','Synthetic A'),('00000000-0000-0000-0000-000000000002','Synthetic B');
INSERT INTO dining_vendor.contracts(id,vendor_id,reference,validity,state) VALUES ('10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','A','[2030-01-01,2031-01-01)','active'),('10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002','B','[2030-01-01,2031-01-01)','active');
INSERT INTO dining_vendor.assignments VALUES ('20000000-0000-0000-0000-000000000001','10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','[2030-01-01,2031-01-01)','COK','lunch','[2030-01-01,2030-07-01)','active');
INSERT INTO dining_vendor.assignments VALUES ('20000000-0000-0000-0000-000000000002','10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002','[2030-01-01,2031-01-01)','COK','lunch','[2030-07-01,2031-01-01)','active');
INSERT INTO dining_vendor.assignments VALUES ('20000000-0000-0000-0000-000000000003','10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','[2030-01-01,2031-01-01)','PVM','lunch','[2030-01-01,2031-01-01)','active');
DO $$ BEGIN
 BEGIN
 INSERT INTO dining_vendor.assignments VALUES ('20000000-0000-0000-0000-000000000004','10000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000002','[2030-01-01,2031-01-01)','COK','lunch','[2030-06-01,2030-08-01)','active');
 RAISE EXCEPTION 'overlap accepted';
 EXCEPTION WHEN exclusion_violation THEN NULL; END;
 BEGIN
 INSERT INTO dining_vendor.assignments VALUES ('20000000-0000-0000-0000-000000000005','10000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000002','[2030-01-01,2031-01-01)','PVM','dinner','[2030-01-01,2031-01-01)','active');
 RAISE EXCEPTION 'cross-vendor contract accepted';
 EXCEPTION WHEN foreign_key_violation THEN NULL; END;
END $$;
INSERT INTO dining_vendor.menus(id,assignment_id,vendor_id,showroom_code,meal,assignment_validity,service_date,revision,status,items,created_by,published_by,published_at) VALUES ('30000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','00000000-0000-0000-0000-000000000001','COK','lunch','[2030-01-01,2030-07-01)','2030-03-01',1,'published','[{"name":"Payasam","special":true,"nonveg":false,"allergen":"milk"}]','synthetic','synthetic',now());
DO $$ BEGIN
 IF NOT EXISTS(SELECT 1 FROM dining_vendor.menus WHERE items->0->>'special'='true') THEN RAISE EXCEPTION 'special flag lost'; END IF;
 BEGIN
 INSERT INTO dining_vendor.menus SELECT '30000000-0000-0000-0000-000000000002',assignment_id,vendor_id,showroom_code,meal,assignment_validity,service_date,2,status,items,created_by,published_by,created_at,published_at FROM dining_vendor.menus;
 RAISE EXCEPTION 'duplicate published menu accepted';
 EXCEPTION WHEN unique_violation THEN NULL; END;
END $$;
ROLLBACK;
SELECT 'DIN-VND-002 synthetic checks passed' AS result;
