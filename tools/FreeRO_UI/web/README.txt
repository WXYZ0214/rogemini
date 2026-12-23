FreeRO_UI test status endpoint (autofarmfix2, TEST server only)
- URL: /api/afui_test/s.php?t=<token>  (/api/ is already excluded from the :3338 proxy in httpd-vhosts.conf)
- reads <DOCUMENT_ROOT>/../afui_test_data/<md5(token)>.txt (outside web root)
- test map-server writes those files (conf/import/map_conf.txt: afui_data_dir)
- no database access
