"""
User requirements for SAMD_QMS and their traceability to verification.

Each requirement has an ID, a risk (H/M/L: impact on product safety, record integrity or
regulatory compliance if it failed), and either automated tests (run by ``manage.py run_oq``) or
a manual protocol from the validation plan (installation and performance qualification).

Keep this file in step with the validation plan: adding or changing a requirement is a change to
the validated state.
"""

REQUIREMENTS = [
    # id, area, requirement, risk, automated tests (module.Class.method), manual protocols
    ("URS-01", "Access", "Only signed-in users holding a QMS role can see QMS data.", "H",
     ["tests.ViewTests.test_login_required",
      "test_modules.SecurityTests.test_user_without_role_sees_pending_page"], []),
    ("URS-02", "Access", "People see and act only on devices whose team they belong to (they may "
     "be on several), unless they have All-device access. Enforced in pages, forms and business "
     "rules.", "H",
     ["test_teams.TeamTests.test_accessible_devices",
      "test_teams.TeamTests.test_other_teams_records_are_invisible",
      "test_teams.TeamTests.test_switcher_only_offers_own_devices",
      "test_teams.TeamTests.test_multi_team_member_and_head_see_both",
      "test_teams.TeamTests.test_documents",
      "test_teams.TeamTests.test_services_refuse_other_teams_even_when_called_directly",
      "test_teams.TeamTests.test_forms_refuse_other_teams_devices_hazards_and_links"],
     ["PQ-02"]),
    ("URS-03", "Access", "Device teams and the roles on them are managed by Device admins and QA "
     "on the device; nobody changes their own roles; changes are audited; a device always keeps "
     "a member, and one who can manage its team.", "H",
     ["test_teams.TeamTests.test_qa_on_team_manages_it_and_changes_are_audited",
      "test_teams.TeamTests.test_last_member_cannot_be_removed",
      "test_teams.TeamTests.test_device_creator_joins_team",
      "test_roles.TeamPageTests.test_device_admin_changes_roles_and_it_is_audited",
      "test_roles.TeamPageTests.test_nobody_changes_their_own_roles",
      "test_roles.TeamPageTests.test_engineer_cannot_change_roles",
      "test_roles.TeamPageTests.test_a_team_keeps_someone_who_can_manage_it",
      "test_roles.TeamPageTests.test_adding_an_existing_user_needs_roles",
      "test_roles.TeamPageTests.test_team_panel_shows_roles_per_device",
      "test_roles.TeamPageTests.test_device_creator_is_qa_and_device_admin"], []),
    ("URS-06", "Access", "Roles are held per device: a person can hold different roles on "
     "different devices, and every role check (workflow steps, approvals, emails, training) uses "
     "the role on the item's device. Roles from earlier releases are moved onto teams without "
     "anyone gaining or losing a permission.", "H",
     ["test_roles.PerDeviceRoleTests.test_roles_apply_only_on_their_device",
      "test_roles.PerDeviceRoleTests.test_workflow_approval_checks_the_records_device",
      "test_roles.PerDeviceRoleTests.test_organisation_wide_role_applies_only_where_the_person_can_see",
      "test_roles.PerDeviceRoleTests.test_inactive_membership_or_retired_device_gives_no_role",
      "test_roles.PerDeviceRoleTests.test_device_admin_manages_team_but_cannot_approve_or_open_records",
      "test_roles.PerDeviceRoleTests.test_set_roles_validates_and_orders",
      "test_roles.PerDeviceRoleTests.test_emails_go_to_the_role_on_that_device",
      "test_roles.PerDeviceRoleTests.test_training_follows_the_role_on_the_documents_device",
      "test_roles.RoleMigrationTests.test_roles_move_to_teams"], ["PQ-02"]),
    ("URS-07", "Access", "Device admins and QA invite people by email to the devices whose team "
     "they manage, with roles on each. A new person registers from the link only with single "
     "sign-on that verifies the invited address; no local username and password. The link is "
     "single use, expires, can only be accepted by an account with the invited address, can be "
     "resent or revoked, and is stored only as a hash; invitations and acceptances are "
     "audited.", "H",
     ["test_invitations.InvitationTests.test_invitation_email_lists_devices_roles_and_expiry",
      "test_invitations.InvitationTests.test_only_the_token_hash_is_stored",
      "test_invitations.InvitationTests.test_you_can_only_grant_roles_on_teams_you_manage",
      "test_invitations.InvitationTests.test_input_is_checked",
      "test_invitations.InvitationTests.test_one_pending_invitation_per_person_and_device",
      "test_invitations.InvitationTests.test_new_person_registers_only_with_single_sign_on",
      "test_invitations.InvitationTests.test_without_single_sign_on_nobody_can_register_from_an_invitation",
      "test_invitations.InvitationTests.test_new_person_registers_with_single_sign_on_and_joins_each_team",
      "test_invitations.InvitationTests.test_existing_account_signs_in_and_roles_are_added_not_replaced",
      "test_invitations.InvitationTests.test_another_account_cannot_accept",
      "test_invitations.InvitationTests.test_expired_invitation_is_refused_until_resent",
      "test_invitations.InvitationTests.test_revoked_invitation_cannot_be_used",
      "test_invitations.InvitationTests.test_grants_are_rechecked_when_accepted",
      "test_invitations.InvitationTests.test_unknown_link_is_not_found",
      "test_invitations.InvitationTests.test_invite_page_lists_only_managed_devices",
      "test_invitations.InvitationTests.test_invitations_page_and_device_panel",
      "test_invitations.InvitationTests.test_single_sign_on_signup_allowed_only_for_the_invited_address"], ["PQ-09"]),
    ("URS-04", "Access", "Single sign-on with Google, Microsoft, LinkedIn, ORCID and GitHub; no "
     "local self-sign-up; new SSO accounts only for verified emails in allowed domains; "
     "CSRF-safe start.", "H",
     ["test_modules.SSOTests.test_login_page_offers_all_five_providers",
      "test_modules.SSOTests.test_provider_redirects",
      "test_modules.SSOTests.test_get_does_not_start_login",
      "test_modules.SSOTests.test_signup_rules",
      "test_modules.SSOTests.test_provider_config_from_environment",
      "test_modules.ConnectedAccountsTests.test_page_offers_connect_buttons_for_configured_providers",
      "test_modules.ConnectedAccountsTests.test_page_explains_when_no_provider_is_switched_on",
      "test_modules.ConnectedAccountsTests.test_connected_account_is_listed_and_can_be_removed"],
     ["IQ-05", "PQ-01"]),
    ("URS-05", "Access", "Logins, failed logins and role changes are recorded.", "M",
     ["test_modules.SecurityTests.test_login_events_and_role_changes_are_audited"], []),

    ("URS-08", "Access", "Visitors see a public landing page describing SAMD_QMS (at most 300 "
     "words) with no QMS data. They can request an account only after passing a captcha and "
     "then registering with single sign-on (Google, Microsoft, LinkedIn or ORCID); no local "
     "self-sign-up. A captcha solution is signed, expires and works once for the browser it "
     "was issued to. An email address not verified by the provider is confirmed by link "
     "before the request is reviewed.", "H",
     ["test_access_requests.LandingTests.test_visitors_get_the_landing_page_in_under_300_words",
      "test_access_requests.LandingTests.test_signed_in_members_get_the_dashboard",
      "test_access_requests.LandingTests.test_sign_in_page_links_to_the_request",
      "test_access_requests.CaptchaTests.test_solution_is_accepted_once",
      "test_access_requests.CaptchaTests.test_wrong_tampered_expired_or_foreign_solutions_fail",
      "test_access_requests.CaptchaTests.test_turnstile_backend_checks_the_token_with_cloudflare",
      "test_access_requests.RegistrationTests.test_captcha_then_only_the_four_providers",
      "test_access_requests.RegistrationTests.test_sso_may_create_an_account_only_after_the_captcha_and_with_allowed_providers",
      "test_access_requests.RegistrationTests.test_orcid_registration_end_to_end_creates_a_roleless_account",
      "test_access_requests.RegistrationTests.test_signed_in_people_skip_the_captcha",
      "test_access_requests.RequestAndReviewTests.test_verified_email_goes_straight_to_review",
      "test_access_requests.RequestAndReviewTests.test_orcid_email_is_confirmed_by_link_first",
      "test_access_requests.RequestAndReviewTests.test_one_open_request_and_none_for_people_with_access"],
     ["PQ-10"]),
    ("URS-09", "Access", "An account request gives no access. Device admins and QA see requests "
     "and approve one by adding the person to a device team they manage, with roles; only QA "
     "declines, with a reason emailed to the person. Decisions are final and audited.", "H",
     ["test_access_requests.RequestAndReviewTests.test_request_gives_no_access_until_approved",
      "test_access_requests.RequestAndReviewTests.test_device_admin_or_qa_approves_onto_a_team_they_manage",
      "test_access_requests.RequestAndReviewTests.test_qa_declines_with_a_reason",
      "test_access_requests.RequestAndReviewTests.test_list_is_for_team_managers_only"],
     ["PQ-10"]),
    ("URS-10", "Records", "Status changes only through defined workflow steps, each requiring "
     "its information before it is allowed.", "H",
     ["tests.ProblemReportWorkflowTests.test_full_lifecycle_with_traceability_and_signature",
      "tests.ProblemReportWorkflowTests.test_status_cannot_be_set_directly",
      "tests.ProblemReportWorkflowTests.test_reject_needs_comment",
      "tests.ViewTests.test_pages_render_and_transition_via_ui"], ["PQ-03"]),
    ("URS-11", "Records", "Workflow steps are restricted to the roles defined for them.", "H",
     ["tests.ProblemReportWorkflowTests.test_full_lifecycle_with_traceability_and_signature",
      "test_modules.SupplierTests.test_evaluation_requires_signature_and_qa"], []),
    ("URS-12", "Records", "Required traceability is enforced: a Problem Report needs its fixing "
     "Change Request; a reportable complaint needs its Incident.", "H",
     ["tests.ProblemReportWorkflowTests.test_full_lifecycle_with_traceability_and_signature",
      "tests.ComplaintTests.test_reportable_complaint_needs_incident_link"], []),
    ("URS-13", "Records", "Quality records cannot be deleted; closed records cannot be edited; "
     "every record belongs to a device.", "H",
     ["tests.ProblemReportWorkflowTests.test_records_cannot_be_deleted",
      "tests.ProblemReportWorkflowTests.test_closed_records_are_locked",
      "test_devices.DeviceScopingTests.test_records_must_have_a_device"], []),
    ("URS-14", "Records", "Incident reporting deadlines are calculated from the date aware and "
     "flagged when overdue.", "H",
     ["tests.IncidentTests.test_report_due_and_overdue"], ["PQ-04"]),
    ("URS-15", "Records", "Dates are validated (date aware cannot be in the future).", "L",
     ["tests.ComplaintTests.test_date_aware_cannot_be_future"], []),

    ("URS-20", "Signatures", "Approvals require re-entering a password or signing PIN; each "
     "signature records signer, meaning, time and a hash of the state signed.", "H",
     ["tests.ProblemReportWorkflowTests.test_full_lifecycle_with_traceability_and_signature",
      "test_modules.PageTests.test_signature_by_ui",
      "test_modules.SecurityTests.test_signing_pin_replaces_password"], []),
    ("URS-21", "Signatures", "Independent approval: authors cannot approve their own work.", "H",
     ["tests.IndependenceTests.test_author_cannot_approve_own_change",
      "test_modules.DocumentControlTests.test_full_lifecycle_supersedes_and_assigns_training",
      "test_devices.TechnicalFileBuildTests.test_approval_rules"], []),
    ("URS-22", "Signatures", "Signatures cannot be changed or deleted.", "H",
     ["tests.AuditTests.test_signatures_are_immutable"], []),
    ("URS-23", "Signatures", "Users without a local password (SSO) can only sign with a "
     "signing PIN.", "M",
     ["test_modules.SecurityTests.test_sso_user_without_password_cannot_sign_without_pin"],
     ["PQ-01"]),
    ("URS-24", "Signatures", "On production, only people whose identity is confirmed by an "
     "approved institutional single sign-on provider (connected account, and a verified email "
     "address at an approved domain when domains are set) can sign; this applies to "
     "superusers too. Other environments are not restricted.", "H",
     ["test_signer_identity.SignerIdentityTests.test_without_the_setting_anyone_with_the_role_signs",
      "test_signer_identity.SignerIdentityTests.test_password_only_account_cannot_sign_even_as_superuser",
      "test_signer_identity.SignerIdentityTests.test_other_providers_do_not_count",
      "test_signer_identity.SignerIdentityTests.test_allowed_provider_needs_a_verified_address_at_the_domain",
      "test_signer_identity.SignerIdentityTests.test_institutional_account_signs_and_wrong_secret_still_fails",
      "test_signer_identity.SignerIdentityTests.test_domains_are_optional"],
     ["IQ-05", "PQ-01"]),

    ("URS-30", "Audit trail", "Every create and change is recorded with who, when, and old and "
     "new values.", "H",
     ["tests.AuditTests.test_changes_are_logged_with_actor",
      "test_devices.DeviceScopingTests.test_device_changes_and_soup_links_are_audited",
      "test_modules.RiskTests.test_record_hazard_links_are_audited"], []),
    ("URS-31", "Audit trail", "The audit trail is append-only and any tampering is detected.", "H",
     ["tests.AuditTests.test_audit_events_are_immutable",
      "tests.AuditTests.test_tampering_is_detected"], ["IQ-06"]),
    ("URS-32", "Audit trail", "The full audit trail is limited to people with All-device "
     "access; per-object trails follow team access.", "M",
     ["test_teams.TeamTests.test_full_audit_trail_needs_all_device_access"], []),

    ("URS-40", "Documents", "Controlled documents follow draft, review, signed approval and "
     "effective; a new effective version supersedes the old; withdrawal is signed.", "H",
     ["test_modules.DocumentControlTests.test_full_lifecycle_supersedes_and_assigns_training",
      "test_modules.DocumentControlTests.test_return_needs_comment_and_obsolete_locks"],
     ["PQ-05"]),
    ("URS-41", "Documents", "Document files are frozen after submission and verified by "
     "checksum before approval and download.", "H",
     ["test_modules.DocumentControlTests.test_submit_requires_file_and_approval_detects_tampering"],
     []),
    ("URS-42", "Training", "Training is assigned to the required roles (and device team) when a "
     "version becomes effective, including new joiners, and completed with a signature.", "M",
     ["test_modules.TrainingTests.test_complete_own_training_with_signature",
      "test_modules.TrainingTests.test_new_joiner_gets_training_via_sync",
      "test_modules.TrainingTests.test_matrix",
      "test_teams.TeamTests.test_training_for_device_documents_goes_to_the_team"], []),

    ("URS-50", "Risk", "Residual risk can only be accepted when scored, controlled, verified "
     "and, if above acceptable, justified; acceptance is signed and locks the hazard. A change "
     "to an accepted hazard reopens it with a recorded reason, so QA accepts the changed risk again.", "H",
     ["test_modules.RiskTests.test_acceptance_rules",
      "test_modules.RiskTests.test_alarp_residual_needs_benefit_risk",
      "test_modules.RiskTests.test_matrix",
      "test_hazard_edit.HazardEditTests.test_open_hazard_changes_in_place_without_a_reason",
      "test_hazard_edit.HazardEditTests.test_accepted_hazard_needs_a_reason_and_nothing_changes_without_one",
      "test_hazard_edit.HazardEditTests.test_changing_an_accepted_hazard_reopens_it_and_audits_the_reason",
      "test_hazard_edit.HazardEditTests.test_retired_hazard_cannot_be_changed",
      "test_hazard_edit.HazardEditTests.test_detail_offers_edit_for_accepted_but_not_retired",
      "test_hazard_edit.HazardEditTests.test_someone_outside_the_device_cannot_edit"
     ], ["PQ-06"]),

    ("URS-55", "Suppliers", "Supplier approval needs a signed QA evaluation; SOUP anomaly "
     "reviews are tracked.", "M",
     ["test_modules.SupplierTests.test_evaluation_requires_signature_and_qa",
      "test_modules.SupplierTests.test_soup_review_overdue"], []),
    ("URS-60", "Attachments", "Uploads are type- and size-checked, need a no-participant-data "
     "confirmation, are checksummed and cannot be changed.", "M",
     ["test_modules.AttachmentTests.test_upload_checksum_and_immutability"], []),
    ("URS-65", "PMS", "Each device gets a PMS schedule; activities are created ahead of their due "
     "date without duplicates.", "M",
     ["tests.PMSTests.test_generation_is_idempotent_and_advances",
      "tests.PMSTests.test_add_months_month_end",
      "tests.PMSTests.test_seed_command",
      "test_devices.DeviceScopingTests.test_pms_setup_per_device_and_activities_carry_device",
      "test_devices.DeviceScopingTests.test_only_qa_creates_devices_and_pms_is_scheduled"],
     ["IQ-07"]),
    ("URS-66", "Notifications", "Emails reach the right people, only on the device's team, "
     "including urgent incident alerts and daily reminders.", "M",
     ["test_modules.NotificationTests.test_incident_and_assignment_emails",
      "test_modules.NotificationTests.test_daily_reminders",
      "test_teams.TeamTests.test_notifications_go_only_to_the_team"], ["IQ-04"]),

    ("URS-70", "Devices", "Data is kept per device; the device switcher filters every list "
     "safely. After sign-in people see the devices whose team they are on, with their roles on "
     "each, and open one device's QMS; Devices in the top bar switches to another.", "M",
     ["test_devices.DeviceScopingTests.test_switcher_filters_lists",
      "test_devices.DeviceScopingTests.test_switcher_rejects_external_redirect",
      "test_devices.DeviceChoiceTests.test_sign_in_lands_on_the_list_of_your_devices_and_roles",
      "test_devices.DeviceChoiceTests.test_a_link_followed_before_signing_in_still_wins",
      "test_devices.DeviceChoiceTests."
      "test_opening_a_device_loads_its_qms_and_devices_switches_to_another",
      "test_devices.DeviceChoiceTests.test_cannot_open_a_device_whose_team_you_are_not_on",
      "test_devices.DeviceChoiceTests.test_device_admin_alone_sees_the_role_but_no_open_button",
      "test_devices.DeviceChoiceTests.test_organisation_wide_roles_are_marked",
      "test_ui.DeviceSwitcherTests.test_sign_in_shows_your_devices_and_opens_one",
      "test_devices.CompletenessTests.test_other_devices_data_is_excluded"], []),
    ("URS-74", "Devices", "The organisation profile records the organisation's EU MDR economic "
     "operator roles (manufacturer, authorised representative, importer, distributor); each "
     "device records which of them apply, shown on the device page and in technical file "
     "section 1. Only QA held organisation-wide changes the profile, and changes are audited.",
     "M",
     ["test_organisation.OrganisationProfileTests."
      "test_organisation_wide_qa_sets_up_the_profile_and_it_is_audited",
      "test_organisation.OrganisationProfileTests.test_device_level_qa_cannot_change_the_profile",
      "test_organisation.OrganisationProfileTests."
      "test_a_role_still_set_on_a_device_cannot_be_removed",
      "test_organisation.DeviceOperatorRoleTests.test_device_offers_only_the_organisations_roles",
      "test_organisation.DeviceOperatorRoleTests.test_a_profile_without_roles_offers_all_four",
      "test_organisation.DeviceOperatorRoleTests."
      "test_manufacturer_role_fills_in_the_manufacturer_from_the_profile",
      "test_organisation.DeviceOperatorRoleTests.test_an_entered_manufacturer_is_kept",
      "test_organisation.DeviceOperatorRoleTests."
      "test_role_shows_on_the_device_page_and_in_the_technical_file",
      "test_organisation.DeviceOperatorRoleTests."
      "test_completeness_check_warns_until_the_role_is_set"], []),
    ("URS-71", "Technical file", "The technical file contains the device's data and effective "
     "documents in MDR Annex II/III order, and the completeness check reports gaps correctly.",
     "H",
     ["test_devices.CompletenessTests.test_empty_device_has_errors",
      "test_devices.CompletenessTests.test_each_framework_offers_its_own_classes",
      "test_devices.CompletenessTests."
      "test_a_market_with_its_class_not_determined_blocks_approval",
      "test_devices.CompletenessTests.test_technical_file_lists_the_class_for_each_market",
      "test_devices.CompletenessTests.test_complete_device_has_no_gaps",
      "test_devices.CompletenessTests.test_on_market_requires_declaration_and_unaccepted_unacceptable_risk_is_error",
      "test_devices.CompletenessTests.test_qms_wide_documents_count_for_every_device",
      "test_devices.TechnicalFileBuildTests.test_package_contents_manifest_and_formats"],
     ["PQ-07"]),
    ("URS-72", "Technical file", "Builds are frozen and checksummed; approval needs QA, no "
     "errors, justified warnings and an independent signature.", "H",
     ["test_devices.TechnicalFileBuildTests.test_builds_are_frozen",
      "test_devices.TechnicalFileBuildTests.test_approval_rules",
      "test_devices.TechnicalFileBuildTests.test_download_detects_tampering"], []),
    ("URS-73", "Devices", "Each device defines its own software items; records, hazards and SOUP "
     "items accept only their device's items; data from earlier releases is migrated without "
     "changing its meaning.", "M",
     ["test_devices.SoftwareItemTests.test_list_ignores_blanks_and_duplicates",
      "test_devices.SoftwareItemTests.test_record_must_use_its_devices_items_and_spelling_is_normalised",
      "test_devices.SoftwareItemTests.test_device_without_a_list_accepts_any_item",
      "test_devices.SoftwareItemTests.test_suggestions_come_only_from_the_users_devices",
      "test_devices.SoftwareItemTests.test_hazard_and_soup_forms_check_items",
      "test_devices.SoftwareItemTests.test_device_page_lists_items",
      "test_devices.SoftwareItemMigrationTests.test_codes_become_labels_and_device_lists_are_filled"],
     []),
    ("URS-80", "Usability", "Every page renders for authorised users.", "L",
     ["test_modules.PageTests.test_all_pages_render",
      "test_devices.TechnicalFileBuildTests.test_pages"], ["PQ-08"]),
    ("URS-81", "Usability", "Every page links to the help for that page, every form field has a "
     "help icon, and the help ships with the release so it matches the version in use.", "L",
     ["test_help.HelpContentTests.test_every_page_has_a_help_section_that_exists",
      "test_help.HelpContentTests.test_every_form_field_has_help_and_a_reference_entry",
      "test_help.HelpContentTests.test_plain_html_fields_use_registered_help",
      "test_help.HelpContentTests.test_every_plain_input_in_templates_has_a_help_icon",
      "test_help.HelpContentTests.test_topics_render_with_their_field_reference",
      "test_help.HelpContentTests.test_help_has_no_device_specific_names",
      "test_help.HelpPageTests.test_help_is_open_without_signing_in",
      "test_help.HelpPageTests.test_header_links_to_the_help_for_the_current_page",
      "test_help.HelpPageTests.test_each_visible_form_field_gets_an_icon",
      "test_help.HelpPageTests.test_icon_markup_is_accessible_and_escaped",
      "test_help.HelpPageTests.test_pages_render_for_qa_with_help_link"], ["PQ-08"]),

    # Verified only manually, in the target environment
    ("URS-82", "Usability", "Every page, including sign-in, help and administration, shows the "
     "release version and source commit at the top and the copyright notice at the foot; the "
     "health endpoint and OQ evidence report the same commit.", "M",
     ["test_release.ReleaseBannerTests.test_signed_out_pages",
      "test_release.ReleaseBannerTests.test_signed_in_pages",
      "test_release.ReleaseBannerTests.test_admin_pages",
      "test_release.ReleaseBannerTests.test_unknown_commit_is_shown_as_unknown",
      "test_release.ReleaseBannerTests.test_oq_report_carries_the_notice_and_commit",
      "test_ops.HealthTests.test_healthz_ok_without_login_and_reveals_only_status"],
     ["IQ-01"]),
    ("URS-170", "Validation", "The requirement list is checked on every test run: each "
     "requirement ID is unique and follows the URS-<number> pattern, and every test a "
     "requirement cites exists.", "M",
     ["test_validation.RequirementListTests.test_requirement_ids_are_unique",
      "test_validation.RequirementListTests.test_requirement_ids_follow_the_pattern",
      "test_validation.RequirementListTests.test_every_cited_test_exists"],
     []),
    ("URS-171", "Access", "Several instances served under different URL prefixes on one "
     "domain keep separate session and CSRF cookies (their own names and paths), so signing in "
     "to one does not affect another; an instance at the domain root keeps the default cookies.",
     "M",
     ["test_url_prefix_cookies.UrlPrefixCookieTests.test_a_prefixed_instance_has_its_own_cookie_names_and_paths",
      "test_url_prefix_cookies.UrlPrefixCookieTests.test_two_prefixes_do_not_share_cookies",
      "test_url_prefix_cookies.UrlPrefixCookieTests.test_the_domain_root_keeps_the_default_cookies"],
     []),
    ("URS-83", "Usability", "The main user journeys work in a real web browser (Chromium) with "
     "no script errors: signing in from the landing page, every main page, help links and "
     "field help, the device switcher, raising and signing a record, the account-request "
     "captcha, and the invitation page.", "M",
     ["test_ui.SignInAndNavigationTests.test_visitor_sees_the_landing_page_and_signs_in",
      "test_ui.SignInAndNavigationTests.test_every_main_page_opens_without_browser_errors",
      "test_ui.SignInAndNavigationTests.test_help_link_and_field_help_popover",
      "test_ui.DeviceSwitcherTests.test_switcher_limits_the_record_list_to_one_device",
      "test_ui.RecordWorkflowTests.test_problem_report_from_creation_to_a_signed_rejection",
      "test_ui.RegistrationTests.test_captcha_is_solved_in_the_browser_then_providers_are_offered",
      "test_ui.RegistrationTests.test_invitation_link_offers_only_single_sign_on"],
     ["PQ-08"]),
    ("URS-90", "Operation", "Data and files can be backed up and restored without loss, and the "
     "audit chain verifies after restore.", "H", [], ["IQ-08"]),
    ("URS-91", "Operation", "The service is reachable only over HTTPS, with secure cookies and "
     "session time-out. On production, Django admin answers only through the SSH tunnel, not "
     "on the public site.", "H",
     ["test_admin_access.AdminAccessTests.test_admin_answers_everywhere_when_no_hosts_are_set",
      "test_admin_access.AdminAccessTests.test_admin_only_through_the_tunnel_host",
      "test_admin_access.AdminAccessTests.test_admin_stays_on_the_tunnel_under_a_sub_path"],
     ["IQ-03"]),
    ("URS-92", "Operation", "Scheduled jobs (backup, PMS generation, reminders, audit "
     "verification) run daily and alert on failure.", "M",
     ["test_ops.SchedulerTests.test_next_run",
      "test_ops.SchedulerTests.test_failed_job_sends_alert_and_successful_job_does_not",
      "test_ops.SchedulerTests.test_missing_command_is_a_failure",
      "test_ops.SchedulerTests.test_alert_needs_recipients",
      "test_ops.SchedulerTests.test_unknown_job_is_refused"], ["IQ-07"]),
    ("URS-94", "Operation", "A health endpoint reports whether the database and file storage "
     "work, without login and without revealing data, for the proxy and monitoring.", "M",
     ["test_ops.HealthTests.test_healthz_ok_without_login_and_reveals_only_status",
      "test_ops.HealthTests.test_healthz_fails_when_storage_is_unavailable",
      "test_ops.HealthTests.test_healthz_is_get_only"], ["IQ-03"]),
    ("URS-93", "Operation", "Response times are acceptable with the expected data volume.", "L",
     [], ["PQ-08"]),
    ("URS-95", "Records", "Management reviews are recorded with their attendees, the inputs "
     "considered, the decisions and the resource needs, and closed only with a QA signature.", "H",
     ["test_compliance_records.ManagementReviewTests.test_held_review_needs_inputs_and_closes_with_outputs"], []),
    ("URS-96", "Records", "Internal audits cannot be led by the auditee of the area audited, and "
     "are closed by someone other than their author (ISO 13485 8.2.4).", "H",
     ["test_compliance_records.InternalAuditTests.test_lead_auditor_cannot_audit_their_own_area",
      "test_compliance_records.InternalAuditTests.test_independent_auditor_runs_and_qa_closes",
      "test_compliance_records.InternalAuditTests.test_closer_may_not_be_the_record_author"], []),
    ("URS-97", "Records", "Nonconforming product is dispositioned by QA, a concession needs its "
     "justification and the risk file checked, and the disposition is verified before closure "
     "(ISO 13485 8.3).", "H",
     ["test_compliance_records.NonconformanceTests.test_disposition_needs_a_choice_and_qa_signature",
      "test_compliance_records.NonconformanceTests.test_concession_needs_justification_and_risk_file_checked",
      "test_compliance_records.NonconformanceTests.test_disposition_is_verified_then_closed"], []),
    ("URS-98", "Records", "Design inputs, outputs and reviews need acceptance criteria, and design "
     "reviews need participants and a date; approval is independent and locks the record "
     "(ISO 13485 7.3.3 to 7.3.5).", "H",
     ["test_compliance_records.DesignControlTests.test_output_needs_acceptance_criteria",
      "test_compliance_records.DesignControlTests.test_review_needs_participants_and_date",
      "test_compliance_records.DesignControlTests.test_approval_is_independent"], []),
    ("URS-99", "Records", "Closed records and withdrawn documents are kept for the device's "
     "expected lifetime and at least two years, and the retention end date is reported; "
     "nothing is deleted (ISO 13485 4.2.4, 4.2.5).", "M",
     ["test_compliance_records.RetentionTests.test_add_years_handles_leap_day",
      "test_compliance_records.RetentionTests.test_minimum_is_two_years_without_lifetime",
      "test_compliance_records.RetentionTests.test_expected_lifetime_extends_retention",
      "test_compliance_records.RetentionTests.test_closed_record_and_withdrawn_document_are_listed",
      "test_compliance_records.RetentionTests.test_report_command_prints_items_and_flags_missing_lifetime",
      "test_compliance_records.RecordPrefixTests.test_new_types_have_prefixes_and_fields"], []),
    ("URS-100", "Records", "Nonconforming product and design control records can be rejected only "
     "with a stated reason, and a rejected record is locked.", "H",
     ["test_compliance_records.RejectionTests.test_nonconformance_can_be_rejected_with_a_reason",
      "test_compliance_records.RejectionTests.test_design_review_can_be_rejected_with_a_reason"],
     []),
    ("URS-101", "Records", "The management review, internal audit, nonconforming product and "
     "design control records can be created and moved on in the browser, and a step is refused "
     "in the browser when its required fields are missing.", "H",
     ["test_compliance_records.WebUITests.test_each_new_type_is_created_and_detail_renders",
      "test_compliance_records.WebUITests.test_transition_is_refused_in_the_browser_without_required_fields"],
     []),
    ("URS-102", "Records", "Withdrawn QMS-wide documents are kept for the longest expected lifetime "
     "of the active devices, and each device's expected lifetime can be set on its record.", "M",
     ["test_compliance_records.RetentionOfQmsWideDocumentTests.test_qms_wide_document_uses_the_longest_device_lifetime",
      "test_compliance_records.WebUITests.test_device_form_offers_expected_lifetime"],
     []),
    ("URS-103", "Devices", "Each device's page shows its documentation route: six stages from "
     "set-up to release and post-market, each with checks worked out from the QMS's own data, "
     "the gate checks marked, and a link to where each open check is fixed.", "L",
     ["test_doc_route.DocumentationRouteTests.test_new_device_starts_at_stage_one_with_nothing_done_beyond_its_record",
      "test_doc_route.DocumentationRouteTests.test_checks_follow_the_device_record",
      "test_doc_route.DocumentationRouteTests.test_risk_gate_needs_a_control_on_every_hazard",
      "test_doc_route.DocumentationRouteTests.test_evidence_documents_complete_stage_five",
      "test_doc_route.DocumentationRouteTests.test_overall_is_the_share_of_checks_that_pass",
      "test_doc_route.DocumentationRouteTests.test_device_page_shows_the_route_with_links_to_fix_open_checks"],
     []),
    ("URS-104", "Access", "The People page lists the people on the devices you can see, with their "
     "roles on each, and organisation-wide role holders read-only. Edit controls appear only to "
     "people who can manage that device's team, and never on their own row.", "H",
     ["test_people.PeopleTests.test_lists_only_people_on_visible_devices",
      "test_people.PeopleTests.test_people_without_manage_rights_see_no_edit_controls",
      "test_people.PeopleTests.test_manager_sees_controls_but_not_for_own_row",
      "test_people.PeopleTests.test_organisation_wide_roles_are_listed_read_only"],
     []),
    ("URS-105", "Access", "A team manager can add an existing account to a device team, change a "
     "member's roles and responsibility, and remove a member (deactivated, not deleted), only on "
     "devices whose team they manage. Each change is audited, and the page returns only to an "
     "address on this site.", "H",
     ["test_people.PeopleTests.test_manager_adds_existing_account_and_it_is_audited",
      "test_people.PeopleTests.test_manager_changes_roles_and_it_is_audited",
      "test_people.PeopleTests.test_manager_removes_person_and_it_is_audited",
      "test_people.PeopleTests.test_manager_cannot_change_roles_on_another_device",
      "test_people.PeopleTests.test_return_address_must_be_on_this_site"],
     []),
    ("URS-106", "Access", "Someone holding several roles can choose one to act as for their "
     "session (all roles by default). The choice only narrows: it limits their permissions on "
     "the device and the functions shown, a role they don't hold can't be chosen, and one they no "
     "longer hold is dropped. The switcher appears only to people with several roles, and "
     "returns only to an address on this site.", "H",
     ["test_role_lens.ActingAsTests.test_all_roles_by_default",
      "test_role_lens.ActingAsTests.test_choosing_a_role_limits_the_functions_shown",
      "test_role_lens.ActingAsTests.test_choice_limits_permissions_on_the_device",
      "test_role_lens.ActingAsTests.test_cannot_choose_a_role_not_held",
      "test_role_lens.ActingAsTests.test_a_held_role_no_longer_held_is_dropped",
      "test_role_lens.ActingAsTests.test_switcher_only_shown_to_people_with_several_roles",
      "test_role_lens.ActingAsTests.test_return_address_must_be_on_this_site",
      "test_role_lens.ActingAsTests.test_functions_follow_the_workflow"],
     []),
    ("URS-107", "Usability", "Each device has a task board for each person with a role on it: "
     "workflow steps they can take now (to do), steps of theirs waiting on another role, and "
     "done. Closed records drop off. People with no role on the device get no board and can't "
     "open its page.", "M",
     ["test_tasks.TaskBoardTests.test_qa_sees_the_closing_step_to_do",
      "test_tasks.TaskBoardTests.test_engineer_owner_sees_it_waiting_on_qa",
      "test_tasks.TaskBoardTests.test_closed_records_drop_off_the_board",
      "test_tasks.TaskBoardTests.test_nobody_without_a_role_on_the_device_gets_a_board",
      "test_tasks.TaskBoardTests.test_page_shows_the_board_to_a_member",
      "test_tasks.TaskBoardTests.test_page_refuses_someone_with_no_role_on_the_device"],
     []),
    ("URS-108", "Devices", "Each device has an approval gate for stages 2, 4, 5 and 6 of its "
     "documentation route, created once. Only the gate's approver role can approve it, and the "
     "approver is recorded. An open gate is a to-do only for people who can approve it, and the "
     "gate list says whether the viewer can approve each one now.", "H",
     ["test_tasks.StageGateTests.test_gates_are_created_for_the_device_route",
      "test_tasks.StageGateTests.test_only_the_approver_role_can_approve_a_gate",
      "test_tasks.StageGateTests.test_open_gate_is_to_do_for_its_approver_only",
      "test_tasks.StageGateTests.test_gate_lanes_say_who_can_approve_now"],
     []),
    ("URS-109", "Devices", "A device team's roles are visible to its members. Device admins and QA can change a person's roles, remove them from the team and add an existing account, each change is audited, and organisation-wide roles are shown read-only. A person cannot change their own roles, and a return address must be on this site.", "H",
     [
      "test_people.PeopleTests.test_lists_only_people_on_visible_devices",
      "test_people.PeopleTests.test_people_without_manage_rights_see_no_edit_controls",
      "test_people.PeopleTests.test_manager_sees_controls_but_not_for_own_row",
      "test_people.PeopleTests.test_manager_changes_roles_and_it_is_audited",
      "test_people.PeopleTests.test_manager_removes_person_and_it_is_audited",
      "test_people.PeopleTests.test_manager_adds_existing_account_and_it_is_audited",
      "test_people.PeopleTests.test_manager_cannot_change_roles_on_another_device",
      "test_people.PeopleTests.test_return_address_must_be_on_this_site",
      "test_people.PeopleTests.test_organisation_wide_roles_are_listed_read_only"],
     []),
    ("URS-110", "Devices", "A person who holds several roles can work as one of them. The choice only narrows what they can do, a role they do not hold cannot be chosen, and a stale choice is dropped.", "H",
     [
      "test_role_lens.ActingAsTests.test_all_roles_by_default",
      "test_role_lens.ActingAsTests.test_choosing_a_role_limits_the_functions_shown",
      "test_role_lens.ActingAsTests.test_choice_limits_permissions_on_the_device",
      "test_role_lens.ActingAsTests.test_cannot_choose_a_role_not_held",
      "test_role_lens.ActingAsTests.test_a_held_role_no_longer_held_is_dropped",
      "test_role_lens.ActingAsTests.test_switcher_only_shown_to_people_with_several_roles",
      "test_role_lens.ActingAsTests.test_return_address_must_be_on_this_site",
      "test_role_lens.ActingAsTests.test_functions_follow_the_workflow"],
     []),
    ("URS-111", "Tasks", "Each person's task board for a device shows only the work their roles there can take now, the work they are waiting on, and what they signed recently. A person with no role on the device gets no board.", "M",
     [
      "test_tasks.TaskBoardTests.test_nobody_without_a_role_on_the_device_gets_a_board",
      "test_tasks.TaskBoardTests.test_page_refuses_someone_with_no_role_on_the_device",
      "test_tasks.TaskBoardTests.test_page_shows_the_board_to_a_member",
      "test_tasks.TaskBoardTests.test_qa_sees_the_closing_step_to_do",
      "test_tasks.TaskBoardTests.test_engineer_owner_sees_it_waiting_on_qa",
      "test_tasks.TaskBoardTests.test_closed_records_drop_off_the_board"],
     []),
    ("URS-112", "Approvals", "Approver gates for a device's route open in stage order. Only the holder of the gate's approver role can approve it, approval is an electronic signature, and the next approver is notified when a gate opens.", "H",
     [
      "test_tasks.StageGateTests.test_gates_are_created_for_the_device_route",
      "test_tasks.StageGateTests.test_only_the_approver_role_can_approve_a_gate",
      "test_tasks.StageGateTests.test_gates_open_in_stage_order",
      "test_tasks.StageGateTests.test_approval_is_signed",
      "test_tasks.StageGateTests.test_approval_tells_the_next_approver",
      "test_tasks.StageGateTests.test_open_gate_is_to_do_for_its_approver_only",
      "test_tasks.StageGateTests.test_gate_lanes_say_who_can_approve_now"],
     []),
    ("URS-113", "Documents", "Each document's review is reminded to its owner and device QA once at each stage before the review date and once when overdue.", "M",
     [
      "test_doc_exchange.ReviewReminderTests.test_one_email_per_stage_and_again_when_the_date_changes",
      "test_doc_exchange.ReviewReminderTests.test_no_email_far_from_the_review_date",
      "test_doc_exchange.ReviewReminderTests.test_overdue_document_is_reported_once"],
     []),
    ("URS-114", "Documents", "Effective documents can be exported as folders and zip archives, and markdown files can be imported as draft documents or revisions. Only documents the person can see are exported, and an import needs team membership on the device.", "H",
     [
      "test_doc_exchange.ExportTests.test_export_has_folder_per_document_with_file_and_markdown",
      "test_doc_exchange.ExportTests.test_draft_documents_are_not_exported",
      "test_doc_exchange.ExportTests.test_export_only_shows_documents_the_user_can_see",
      "test_doc_exchange.ExportTests.test_zip_download_for_a_signed_in_user",
      "test_doc_exchange.ImportTests.test_new_markdown_becomes_a_draft_document",
      "test_doc_exchange.ImportTests.test_cannot_import_onto_a_device_you_are_not_on",
      "test_doc_exchange.ImportTests.test_bad_front_matter_is_reported_and_skipped",
      "test_doc_exchange.ImportTests.test_only_markdown_or_zip_is_accepted",
      "test_doc_exchange.ImportTests.test_exported_document_comes_back_as_a_revision",
      "test_doc_exchange.ImportTests.test_zip_of_markdown_imports_each_file",
      "test_doc_exchange.ImportTests.test_import_page_creates_documents"],
     []),
    ("URS-115", "Documents", "A documents git clone is kept in step with the QMS: it commits only when something changed, removes effective documents that are withdrawn, and refuses a folder that is not a git clone.", "M",
     [
      "test_doc_exchange.GitSyncTests.test_commits_changes_and_stays_quiet_when_nothing_changed",
      "test_doc_exchange.GitSyncTests.test_new_effective_version_is_committed",
      "test_doc_exchange.GitSyncTests.test_withdrawn_document_is_removed_from_the_repository",
      "test_doc_exchange.GitSyncTests.test_refuses_a_folder_that_is_not_a_clone"],
     []),
    ("URS-116", "Devices", "A QMS admin manages the application overall: they see every device and can manage every device team without being on it, and only they can appoint or remove a Device admin. A QMS admin holds no working role and signs nothing. Device admins keep managing the other roles on their own teams.", "H",
     [
      "test_qms_admin.QmsAdminTests.test_qms_admin_sees_and_manages_every_device_without_a_membership",
      "test_qms_admin.QmsAdminTests.test_ordinary_user_is_not_a_qms_admin",
      "test_qms_admin.QmsAdminTests.test_device_admin_cannot_add_a_device_admin",
      "test_qms_admin.QmsAdminTests.test_device_admin_cannot_remove_device_admin_from_another_admin",
      "test_qms_admin.QmsAdminTests.test_device_admin_cannot_remove_a_device_admin_from_the_team",
      "test_qms_admin.QmsAdminTests.test_device_admin_can_still_change_ordinary_roles",
      "test_qms_admin.QmsAdminTests.test_qms_admin_appoints_a_device_admin_and_it_is_audited",
      "test_qms_admin.QmsAdminTests.test_qms_admin_removes_a_device_admin",
      "test_qms_admin.QmsAdminTests.test_device_admin_cannot_invite_as_device_admin",
      "test_qms_admin.QmsAdminTests.test_device_admin_can_still_invite_an_engineer",
      "test_qms_admin.QmsAdminTests.test_qms_admin_can_invite_as_device_admin"],
     []),
    ("URS-117", "Devices", "The documentation route panel follows the route set on the device "
     "record (Greenfield stages 1-6 or Retrofit steps A-G), draws it as a diagram, and shows each "
     "approver gate's sign-off beside its checks: approved, awaiting sign-off, checks not passing, "
     "or approved but checks no longer passing. A gate can't be signed while its gate checks fail: "
     "the approver's card and the gate-open email list the failing checks, and the signature is "
     "refused.", "H",
     ["test_doc_route.RouteFollowsDeviceTests.test_retrofit_device_shows_steps_a_to_g",
      "test_doc_route.RouteFollowsDeviceTests.test_gap_assessment_is_an_effective_device_document_with_that_title",
      "test_doc_route.RouteFollowsDeviceTests.test_greenfield_gates_sit_on_stages_2_4_5_and_6",
      "test_doc_route.RouteFollowsDeviceTests.test_signoff_states_follow_checks_and_approval",
      "test_doc_route.RouteFollowsDeviceTests.test_device_page_draws_the_route_diagram",
      "test_doc_route.RouteFollowsDeviceTests.test_failing_gate_checks_stop_signing_and_alert_the_approver",
      "test_doc_route.RouteFollowsDeviceTests.test_once_checks_pass_the_approver_can_sign",
      "test_doc_route.RouteFollowsDeviceTests.test_gate_open_email_alerts_the_approver_to_failing_checks",
      "test_doc_route.GapAssessmentAndDemoTests.test_signed_gate_shows_who_signed_and_when"],
     []),
    ("URS-118", "Devices", "A gap assessment is a device document of the Gap assessment type, which "
     "step A of the Retrofit route reads. Documents titled \"gap assessment\" still count, and a "
     "document for another device does not. The demo data includes a Retrofit device with its gap "
     "assessment, and one signed Greenfield gate, so the route can be seen working.", "H",
     ["test_doc_route.GapAssessmentAndDemoTests.test_gap_assessment_type_satisfies_step_a",
      "test_doc_route.GapAssessmentAndDemoTests.test_title_only_gap_assessment_still_counts",
      "test_doc_route.GapAssessmentAndDemoTests.test_gap_assessment_of_another_device_does_not_count",
      "test_doc_route.DemoDataRouteTests.test_demo_has_a_retrofit_device_and_a_signed_gate"],
     []),
    ("URS-119", "Devices", "Each task on the My tasks board shows the route step it belongs to: a "
     "gate is its own stage, a document follows its technical file section, a record follows its "
     "type, and training follows its document. The board shows the route's stages in colour, lists "
     "To do and Waiting on others in stage order, and marks work that isn't on the route as not tied "
     "to a stage.", "M",
     ["test_tasks.TaskStageTests.test_a_problem_report_belongs_to_release_and_pms",
      "test_tasks.TaskStageTests.test_a_document_belongs_to_the_step_of_its_technical_file_section",
      "test_tasks.TaskStageTests.test_a_gate_belongs_to_its_own_stage",
      "test_tasks.TaskStageTests.test_retrofit_uses_steps_and_the_gap_assessment_is_step_a",
      "test_tasks.TaskStageTests.test_work_not_on_the_route_has_no_stage",
      "test_tasks.TaskStageTests.test_page_groups_by_stage_and_shows_the_route_legend"],
     []),
    ("URS-120", "Surveillance", "New end users register with their name, email and a password, "
     "and cannot use the surveillance pages until they open the activation link sent to their "
     "email. The link is signed, expires after a set number of days, and works once. An email "
     "already in use is refused.", "H",
     ["test_pms.RegistrationTests.test_registration_creates_an_inactive_account_and_sends_an_activation_link",
      "test_pms.RegistrationTests.test_activation_link_activates_the_account_once",
      "test_pms.RegistrationTests.test_forged_or_expired_activation_link_does_not_activate",
      "test_pms.RegistrationTests.test_registration_refuses_an_email_that_already_exists"],
     []),
    ("URS-121", "Surveillance", "Every surveillance page needs a signed-in account with an "
     "authenticator app (TOTP) set up, and a code from that app completed in the session. This "
     "applies whether the person signed in with a password or through single sign-on. Accounts "
     "without an authenticator are sent to set one up first.", "H",
     ["test_pms.SecondFactorTests.test_surveillance_pages_need_a_signed_in_account",
      "test_pms.SecondFactorTests.test_account_without_an_authenticator_is_sent_to_set_one_up",
      "test_pms.SecondFactorTests.test_account_must_enter_a_code_in_each_session",
      "test_pms.SecondFactorTests.test_signed_in_with_a_code_can_use_the_pages"],
     []),
    ("URS-122", "Surveillance", "Feedback, complaints and suspected incidents are recorded with "
     "the device, the kind of reporter, and the details that kind needs. A suspected incident needs "
     "the date it happened and the date the manufacturer became aware of it; the latest reporting "
     "dates are worked out from the awareness date. Each report gets a reference number.", "H",
     ["test_pms.ReportTests.test_end_user_sends_feedback_and_gets_a_reference",
      "test_pms.ReportTests.test_vigilance_report_needs_the_dates_and_harm"],
     []),
    ("URS-123", "Surveillance", "A reporter sees only their own reports. Only QMS staff see all "
     "reports and change their status; an end user who tries gets a refusal and nothing changes.",
     "H",
     ["test_pms.ReportTests.test_reporter_sees_only_their_own_reports",
      "test_pms.ReportTests.test_qms_staff_triage_a_report",
      "test_pms.ReportTests.test_end_user_cannot_triage"],
     []),
    ("URS-124", "Surveillance", "A reporter can link a report to an issue already raised in an "
     "external bug tracker. GitHub, GitLab, Bitbucket and Jira links show a readable reference; "
     "other https links are kept as given; links that are not https are refused.", "M",
     ["test_pms.LinkTests.test_github_issue_and_pull_request_links_are_recognised",
      "test_pms.LinkTests.test_gitlab_bitbucket_and_jira_links_are_recognised",
      "test_pms.LinkTests.test_other_https_links_are_kept_as_other_trackers",
      "test_pms.LinkTests.test_plain_http_links_are_refused",
      "test_pms.ReportTests.test_reporter_links_an_existing_github_issue"],
     []),
    ("URS-125", "Access", "In production, every page of SAMD_QMS needs a signed-in account with "
     "an authenticator app (TOTP) and a code completed in the session, whether the person signed in "
     "with a password or through single sign-on. The sign-in, sign-out and account-setup pages, the "
     "account request page and health checks stay open. The rule is switched off in development, "
     "staging and tests.", "H",
     ["test_two_factor.QmsTwoFactorTests.test_signed_in_qms_user_without_an_authenticator_is_sent_to_set_one_up",
      "test_two_factor.QmsTwoFactorTests.test_qms_user_with_an_authenticator_must_enter_a_code_each_session",
      "test_two_factor.QmsTwoFactorTests.test_qms_pages_open_once_the_code_is_completed",
      "test_two_factor.QmsTwoFactorTests.test_sign_in_and_sign_out_stay_open_without_a_code",
      "test_two_factor.QmsTwoFactorTests.test_keepalive_does_not_replace_the_secret_being_set_up",
      "test_two_factor.QmsTwoFactorTests.test_keepalive_still_needs_a_signed_in_user",
      "test_two_factor.QmsTwoFactorOffTests.test_qms_pages_do_not_ask_for_a_code_when_the_setting_is_off",
      "test_two_factor.SubPathTwoFactorTests.test_surveillance_pages_need_a_code_under_a_sub_path",
      "test_two_factor.RecoveryCodesPageTests.test_download_and_replace_are_buttons"],
     []),
    ("URS-126", "Notifications", "Every notification is kept until it is sent, and is sent after "
     "the change that caused it commits. A change that is rolled back notifies nobody. A message "
     "that cannot be sent is tried again and marked as failed after the maximum attempts. Each "
     "signed-in person sees their own notifications in the inbox, with the same text as the email, "
     "and can open the page each one is about; nobody sees another person's notifications.", "M",
     ["test_inbox.InboxQueueTests.test_message_is_stored_per_person_and_sent_with_a_link",
      "test_inbox.InboxQueueTests.test_rolled_back_change_tells_nobody",
      "test_inbox.InboxQueueTests.test_new_user_message_opens_people_not_django_admin",
      "test_links.SubPathLinkTests.test_a_page_link_has_the_sub_path_once",
      "test_links.SubPathLinkTests.test_invitation_and_confirmation_links_have_the_sub_path_once",
      "test_links.RootLinkTests.test_a_link_at_the_root_is_unchanged",
      "test_inbox.InboxQueueTests.test_nothing_is_stored_when_notifications_are_off",
      "test_inbox.InboxQueueTests.test_failed_send_is_kept_and_sent_on_the_next_run",
      "test_inbox.InboxQueueTests.test_gives_up_after_the_maximum_attempts",
      "test_inbox.InboxQueueTests.test_address_without_an_account_gets_email_but_no_inbox_entry",
      "test_inbox.InboxQueueTests.test_dispatch_command_sends_what_is_waiting",
      "test_inbox.InboxQueueTests.test_scheduler_sweep_sends_what_is_waiting",
      "test_inbox.InboxViewTests.test_each_person_sees_only_their_own_notifications",
      "test_inbox.InboxViewTests.test_opening_marks_it_read_and_goes_to_its_page",
      "test_inbox.InboxViewTests.test_another_persons_notification_cannot_be_opened",
      "test_inbox.InboxViewTests.test_links_to_other_sites_are_never_followed",
      "test_inbox.InboxViewTests.test_mark_all_read_needs_a_post_and_clears_only_my_unread",
      "test_inbox.InboxViewTests.test_header_shows_the_unread_count"],
     []),
    ("URS-127", "Documents", "Each controlled document has a lineage page that shows, for each "
     "version in order, what changed from the version before (the summary and whether the file was "
     "replaced), who approved and signed it, its history, and the document versions it is linked to "
     "with their approvals. A person can link a version to any document version they can see; "
     "documents on teams they are not on are never shown. A link can be removed only while the "
     "version it starts from is a draft or in review, and every link is recorded in the audit trail.", "M",
     ["test_lineage.LinkTests.test_engineer_links_a_version_to_another_document_version",
      "test_lineage.LinkTests.test_a_version_cannot_be_linked_to_itself",
      "test_lineage.LinkTests.test_the_same_link_cannot_be_added_twice",
      "test_lineage.LinkTests.test_a_document_on_another_team_cannot_be_linked_to",
      "test_lineage.LinkTests.test_a_person_outside_the_source_team_cannot_link",
      "test_lineage.LinkTests.test_the_form_offers_only_versions_the_person_can_see",
      "test_lineage.LinkTests.test_a_link_can_be_removed_while_the_version_is_a_draft",
      "test_lineage.LinkTests.test_links_on_an_approved_version_are_locked",
      "test_lineage.LineageViewTests.test_lineage_shows_each_version_in_order_with_what_changed_and_who_approved",
      "test_lineage.LineageViewTests.test_an_unchanged_file_is_reported_as_unchanged",
      "test_lineage.LineageViewTests.test_a_linked_version_shows_the_approvers_of_that_version",
      "test_lineage.LineageViewTests.test_links_to_documents_the_person_cannot_see_are_hidden",
      "test_lineage.LineageViewTests.test_lineage_needs_access_to_the_document",
      "test_lineage.LineageViewTests.test_signed_out_users_are_sent_to_sign_in",
      "test_lineage.LineageViewTests.test_document_page_links_to_the_lineage",
      "test_lineage.LineageViewTests.test_post_adds_a_link_from_the_lineage_page",
      "test_lineage.LineageViewTests.test_post_removes_a_link_while_the_version_is_a_draft",
      "test_lineage.LineageViewTests.test_a_person_outside_the_team_cannot_add_links",
      "test_lineage.LineageViewTests.test_adding_a_link_needs_a_post"],
     []),
    ("URS-128", "Access", "A QMS admin account is created by an administrator from the command line. "
     "The password is entered at a prompt and is never shown; the account is put in the QMS admin "
     "group; a username or email already in use, or a password that fails the password rules, is "
     "refused; and the creation is recorded in the audit trail.", "H",
     ["test_create_qms_admin.CreateQmsAdminTests.test_creates_an_account_in_the_qms_admin_group",
      "test_create_qms_admin.CreateQmsAdminTests.test_creation_is_recorded_in_the_audit_trail",
      "test_create_qms_admin.CreateQmsAdminTests.test_the_group_is_created_if_it_is_missing",
      "test_create_qms_admin.CreateQmsAdminTests.test_an_existing_username_is_refused",
      "test_create_qms_admin.CreateQmsAdminTests.test_an_email_already_in_use_is_refused",
      "test_create_qms_admin.CreateQmsAdminTests.test_mismatched_passwords_create_nothing",
      "test_create_qms_admin.CreateQmsAdminTests.test_a_weak_password_is_refused",
      "test_create_qms_admin.CreateQmsAdminTests.test_email_is_required"],
     []),
    ("URS-129", "Configuration", "The product name shown in page titles, headers, footers, emails, "
     "reports and help is set by QMS_PRODUCT_NAME and defaults to SAMD_QMS. A blank value falls back "
     "to the default, surrounding spaces are trimmed, and a name containing HTML characters is escaped "
     "wherever it is shown.", "L",
     ["test_product_name.ProductNameSettingTests.test_defaults_to_samd_qms_when_not_set",
      "test_product_name.ProductNameSettingTests.test_a_blank_value_falls_back_to_the_default",
      "test_product_name.ProductNameSettingTests.test_is_read_from_the_environment_and_trimmed",
      "test_product_name.ProductNameUseTests.test_pages_show_the_name_and_never_the_default",
      "test_product_name.ProductNameUseTests.test_field_labels_use_the_name",
      "test_product_name.ProductNameUseTests.test_field_reference_on_the_topic_page_uses_the_name",
      "test_product_name.ProductNameUseTests.test_help_text_uses_the_name",
      "test_product_name.ProductNameUseTests.test_a_name_with_html_characters_is_escaped_in_help",
      "test_product_name.ProductNameUseTests.test_notification_subject_uses_the_name"],
     []),
    ("URS-130", "Devices", "A QMS admin or QA creates a device from the web. An administrator can also create the"
     "first device from the command line for a named account, which becomes its QA and Device"
     "admin with the standard PMS schedule. A duplicate name or code, or an unknown or"
     "inactive account, is refused and nothing is created.", "M",
     ["test_devices.FirstDeviceTests.test_qms_admin_creates_the_first_device_on_the_web",
      "test_devices.FirstDeviceTests.test_engineer_and_device_admin_without_qa_cannot_create",
      "test_devices.FirstDeviceTests.test_command_creates_device_with_note",
      "test_devices.FirstDeviceTests.test_command_refuses_duplicates_and_unknown_actor"],
     []),
    ("URS-131", "Access", "A QMS admin edits a person's first and last name, sign-in email address and"
     "organisation-wide roles. Nobody changes their own organisation-wide roles, superusers"
     "are not edited here, an email address used by another active account is refused, and"
     "every change is audited with the old and new values.", "H",
     ["test_people.PersonEditTests.test_only_qms_admins_can_open_or_save",
      "test_people.PersonEditTests.test_admin_edits_name_email_and_roles_and_it_is_audited",
      "test_people.PersonEditTests.test_sign_in_email_follows_the_change",
      "test_people.PersonEditTests.test_email_already_used_by_another_account_is_refused",
      "test_people.PersonEditTests.test_nobody_changes_their_own_organisation_roles",
      "test_people.PersonEditTests.test_superusers_are_not_edited_here",
      "test_people.PersonEditTests.test_people_page_offers_edit_to_qms_admins_only"],
     []),
    ("URS-132", "Access", "A signed-in session ends after a set period without activity (30 minutes by default, set"
     "by QMS_SESSION_IDLE_MINUTES). Before it ends, the page asks whether to continue or log"
     "out, and continuing restarts the period. A session that ends this way returns the person"
     "to sign-in with a notice.", "H",
     ["test_session.SessionKeepAliveTests.test_keep_alive_needs_a_signed_in_session",
      "test_session.SessionKeepAliveTests.test_keep_alive_reports_the_idle_limit_and_restarts_the_clock",
      "test_session.SessionPromptSettingsTests.test_signed_in_pages_carry_the_configured_times",
      "test_session.SessionPromptSettingsTests.test_signed_out_pages_have_no_prompt",
      "test_session.SessionPromptSettingsTests.test_login_explains_an_idle_sign_out"],
     []),
    ("URS-139", "Access", "The roles the standards define are available on every device: "
     "Regulatory affairs (decides complaint reportability, records reports to the MHRA, approves "
     "and issues field safety notices) and Top management (closes management reviews with a "
     "signature, reviews quality objectives).", "H",
     ["test_standards.RoleTests.test_new_roles_are_working_roles_with_groups",
      "test_standards.RoleTests.test_regulatory_affairs_decides_reportability_and_records_the_mhra_report",
      "test_standards.RoleTests.test_top_management_closes_management_review"], []),
    ("URS-140", "Risk", "QA can accept a hazard's residual risk only after the device's Clinical "
     "Safety Officer has signed a clinical safety review of the hazard as it stands (DCB0129). Any "
     "change to the hazard or its controls voids the review, and the Clinical Safety Officer who "
     "signed it cannot also accept the risk.", "H",
     ["test_standards.ClinicalSafetyReviewTests.test_qa_cannot_accept_until_the_cso_signs",
      "test_standards.ClinicalSafetyReviewTests.test_cso_cannot_sign_a_hazard_that_is_not_ready",
      "test_standards.ClinicalSafetyReviewTests.test_a_change_after_the_review_needs_a_new_review",
      "test_standards.ClinicalSafetyReviewTests.test_the_cso_who_reviewed_cannot_also_accept",
      "test_standards.ClinicalSafetyReviewTests.test_review_can_be_switched_off",
      "test_standards.ClinicalSafetyReviewTests.test_hazard_page_offers_the_review_to_the_cso"],
     []),
    ("URS-141", "Records", "A CAPA records whether it is corrective or preventive before actions "
     "are planned; a complaint not investigated needs a written reason signed independently by "
     "QA; an audit that found nonconformities, and a management review that decided actions, "
     "cannot close until linked to the CAPA or Change Request that carries them; design "
     "plans, verification and validation are design records, and verification and validation "
     "need their results and the software version they were done on.", "H",
     ["test_standards.RecordWorkflowTests.test_capa_type_is_required_to_plan",
      "test_standards.RecordWorkflowTests.test_complaint_not_investigated_needs_a_signed_justification",
      "test_standards.RecordWorkflowTests.test_audit_nonconformities_must_go_to_a_capa",
      "test_standards.RecordWorkflowTests.test_review_actions_must_be_tracked",
      "test_standards.RecordWorkflowTests.test_design_verification_needs_its_results_and_version"], []),
    ("URS-142", "Records", "Field safety notices (advisory notices) are recorded with their "
     "reason, the action users must take and the recipients; approved by Regulatory affairs or QA "
     "independently of the author; issued with the date and MHRA reference; and closed by QA with "
     "evidence that recipients acted. Each step is signed.", "H",
     ["test_standards.RecordWorkflowTests.test_field_safety_notice_workflow"], []),
    ("URS-143", "Registers", "Measurable quality objectives are kept with the policy commitment, "
     "measure and target; QA or top management add them and record each review with a "
     "signature; results change only by a signed review and retired objectives are locked.", "M",
     ["test_standards.QualityObjectiveTests.test_qa_or_top_management_adds_and_reviews_with_signature",
      "test_standards.QualityObjectiveTests.test_results_change_only_by_review_and_retired_is_locked",
      "test_standards.RegisterPageTests.test_pages_render_and_sign",
      "test_standards.RegisterPageTests.test_other_teams_cannot_see_a_devices_register_entries"],
     []),
    ("URS-144", "Registers", "QA plans an internal audit programme per device: each process, its "
     "scope and interval. The daily job raises an Internal Audit record before each audit is due, "
     "never a second one while one is open, and moves the next due date on.", "M",
     ["test_standards.AuditProgrammeTests.test_only_qa_plans_the_programme",
      "test_standards.AuditProgrammeTests.test_due_audits_are_raised_once_and_the_date_moves_on",
      "test_standards.AuditProgrammeTests.test_the_daily_job_raises_planned_audits",
      "test_standards.RegisterPageTests.test_engineer_cannot_add_to_qa_registers"], []),
    ("URS-145", "Training", "Competence for each role (education, training, skills, experience) is "
     "recorded and assessed by QA with a signature, never by the person assessed; the "
     "effectiveness of completed training is evaluated and signed by QA, never by the trainee.",
     "M",
     ["test_standards.CompetenceTests.test_qa_assesses_and_nobody_assesses_themselves",
      "test_standards.CompetenceTests.test_training_effectiveness_is_evaluated_by_someone_else"],
     []),
    ("URS-133", "Records", "When a retention period ends, QA records with a signature whether to "
     "retain the item for longer (with a date to decide again) or to approve disposal. Decisions "
     "cannot be changed and nothing is deleted.", "M",
     ["test_standards.RetentionDecisionTests.test_only_ended_retention_can_be_decided",
      "test_standards.RetentionDecisionTests.test_retain_needs_a_future_date_and_hides_it_until_then",
      "test_standards.RetentionDecisionTests.test_disposal_decision_closes_it_and_nothing_is_deleted"],
     []),
    ("URS-134", "Devices", "Each device keeps an Essential Requirements (UK MDR 2002) and/or GSPR "
     "(EU MDR) checklist for the markets it is classified for: whether each requirement applies, "
     "why not, the method of compliance and the evidence. The checklist goes into section 4 of "
     "the technical file; incomplete rows are warnings, and errors once the device is on the "
     "market.", "H",
     ["test_standards.ConformityTests.test_seed_is_idempotent_and_follows_the_markets",
      "test_standards.ConformityTests.test_rows_need_a_decision_justification_or_evidence",
      "test_standards.ConformityTests.test_technical_file_lists_the_checklist_and_its_gaps",
      "test_standards.ConformityTests.test_checklist_page_adds_and_edits_rows"], []),
    ("URS-135", "Documents", "External documents (standards, regulations, guidance) are controlled "
     "documents of their own type with their issuer; each SOUP version records how it was "
     "verified before use, and the technical file lists SOUP with no verification.", "M",
     ["test_standards.ExternalDocumentAndSoupTests.test_external_documents_have_their_own_numbers",
      "test_standards.ExternalDocumentAndSoupTests.test_soup_verification_needs_a_method_and_is_flagged_in_the_technical_file"],
     []),
    ("URS-136", "Surveillance", "A suspected incident records when it happened, the operating "
     "system, browser, other device features and network used, the type of problem, its severity "
     "and the reporter's role in using the device. Time, type, severity and role are required.", "H",
     ["test_pms.IncidentDetailTests.test_incident_records_the_time_device_in_use_and_problem",
      "test_pms.IncidentDetailTests.test_incident_needs_time_problem_type_severity_and_role",
      "test_pms.IncidentDetailTests.test_feedback_keeps_the_short_form"],
     []),
    ("URS-137", "Surveillance", "A reporter chooses whether technical support, the device's "
     "reference contact person, or named device staff may contact them. Contacting them needs the "
     "manufacturer-contact permission, and only people on the device's team can be named.", "H",
     ["test_pms.IncidentDetailTests.test_sharing_a_contact_needs_the_manufacturer_contact_permission",
      "test_pms.IncidentDetailTests.test_only_people_on_the_device_team_can_be_authorised_to_contact"],
     []),
    ("URS-138", "Surveillance", "Screenshots of a problem are checked to be pictures of an allowed "
     "type and size, kept with a SHA-256 checksum, and never changed after they are sent. Only the "
     "reporter and QMS staff can open them.", "M",
     ["test_pms.IncidentDetailTests.test_screenshots_are_kept_with_a_checksum",
      "test_pms.IncidentDetailTests.test_a_file_that_is_not_a_picture_is_refused",
      "test_pms.IncidentDetailTests.test_more_than_five_screenshots_are_refused",
      "test_pms.IncidentDetailTests.test_screenshots_are_shown_to_the_reporter_and_qms_staff_only",
      "test_pms.IncidentDetailTests.test_a_sent_screenshot_cannot_be_changed"],
     []),
    ("URS-146", "Records", "A Change Request cannot be approved until its significance (effect on "
     "safety, performance, intended purpose or the conformity assessment), whether the approved "
     "body or a regulator must be notified, and the rationale for both are recorded.", "H",
     ["test_standards.RecordWorkflowTests.test_change_needs_a_significance_decision_before_approval"],
     []),
    ("URS-147", "Registers", "QA or top management draft the appointment of the management "
     "representative, PRRC or UK Responsible Person with their responsibilities and authority. "
     "It takes effect only when a member of top management other than the appointee signs it, "
     "ends any earlier appointment to the same role, and cannot be changed after signing.", "M",
     ["test_standards.AppointmentTests.test_top_management_signs_and_nobody_signs_their_own",
      "test_standards.AppointmentTests.test_engineer_cannot_draft_an_appointment",
      "test_standards.AppointmentTests.test_a_new_appointment_ends_the_earlier_one",
      "test_standards.AppointmentTests.test_pages_show_who_holds_each_role"],
     []),
    ("URS-148", "Surveillance", "QMS staff on a device's team raise a Complaint, Incident or "
     "Problem Report record from a post-market report. The record is linked to the report and "
     "starts with its details; each report is linked to at most one record.", "H",
     ["test_pms_qms.PmsToQmsTests.test_a_complaint_is_promoted_to_a_linked_qms_complaint",
      "test_pms_qms.PmsToQmsTests.test_only_the_device_team_can_promote",
      "test_pms_qms.PmsToQmsTests.test_triage_pages_promote_and_close"],
     []),
    ("URS-149", "Surveillance", "A post-market report with a QMS record closes only once that "
     "record is closed. A complaint or suspected incident without one closes only with a "
     "justification signed by QA on the device, who is not the reporter; feedback without one "
     "closes with a written reason. Status changes only through triage.", "H",
     ["test_pms_qms.PmsToQmsTests.test_a_report_with_a_qms_record_closes_once_the_record_is_closed",
      "test_pms_qms.PmsToQmsTests.test_a_complaint_without_a_qms_record_needs_a_justification_signed_by_qa",
      "test_pms_qms.PmsToQmsTests.test_qa_cannot_sign_the_closure_of_their_own_report",
      "test_pms_qms.PmsToQmsTests.test_feedback_closes_with_a_reason_and_no_signature",
      "test_pms_qms.PmsToQmsTests.test_status_and_link_change_only_through_triage"],
     []),
    ("URS-150", "Surveillance", "Open post-market reports that state harm or a high or critical "
     "severity are listed on the risk register, and cannot close without the outcome of the "
     "risk register review. Closed reports come under the retention rules.", "H",
     ["test_pms_qms.PmsToQmsTests.test_harm_or_high_severity_needs_the_risk_register_review",
      "test_pms_qms.PmsToQmsTests.test_closed_reports_come_under_retention"],
     []),
    ("URS-151", "Records", "A Software Release records the version, build and artifact checksum, "
     "the Change Requests and Problem Reports it includes (each verified first), its "
     "verification evidence, instructions for use version and known residual anomalies naming "
     "every open Problem Report it doesn't fix, and the UDI-DI when the device has a Basic "
     "UDI-DI. QA other than the author authorises it with a signature.", "H",
     ["test_software_release.SoftwareReleaseTests.test_refs_and_contents_must_be_verified_before_the_release_is",
      "test_software_release.SoftwareReleaseTests.test_qa_authorises_independently_with_a_signature",
      "test_software_release.SoftwareReleaseTests.test_open_problem_reports_must_be_named_as_known_anomalies",
      "test_software_release.SoftwareReleaseTests.test_a_device_with_a_basic_udi_di_needs_the_release_udi_di"],
     []),
    ("URS-152", "Devices", "Deployments record which site runs which authorised release of a "
     "device, from when and until when. A field safety notice lists the sites running the "
     "affected version; the technical file lists authorised releases and warns when the current "
     "version has none.", "M",
     ["test_software_release.SoftwareReleaseTests.test_only_authorised_releases_of_the_device_are_deployed",
      "test_software_release.SoftwareReleaseTests.test_a_field_safety_notice_lists_the_sites_running_the_affected_version",
      "test_software_release.SoftwareReleaseTests.test_pages_and_technical_file"],
     []),
    ("URS-153", "Records", "A design output can be approved only when linked to the approved "
     "design inputs it satisfies; a design verification only when linked to the approved "
     "outputs it verifies; a design validation only when linked to the approved inputs it "
     "validates.", "H",
     ["test_design_trace.DesignTraceTests.test_an_output_needs_an_approved_input_it_satisfies",
      "test_design_trace.DesignTraceTests.test_verification_needs_an_output_and_validation_an_input",
      "test_standards.RecordWorkflowTests.test_design_verification_needs_its_results_and_version"],
     []),
    ("URS-154", "Devices", "Each device has a design trace matrix from inputs to outputs, "
     "verification and validation, which flags inputs with no output, outputs with no "
     "verification and outputs with no input. The matrix and its gaps are in the technical "
     "file.", "M",
     ["test_design_trace.DesignTraceTests.test_the_matrix_shows_the_chain_and_its_gaps"],
     []),
    ("URS-155", "Records", "Change Requests, CAPAs, internal audits and management reviews can "
     "be about the whole QMS (no device); every QMS member can see them. Other record types "
     "always belong to a device. A Change Request to the QMS itself needs its impact on the "
     "QMS and on devices, instead of a software item, before approval.", "H",
     ["test_qms_scope.QmsScopeTests.test_only_some_record_types_can_be_about_the_whole_qms",
      "test_qms_scope.QmsScopeTests.test_a_qms_change_states_its_impact_instead_of_a_software_item",
      "test_qms_scope.QmsScopeTests.test_a_device_change_still_needs_its_software_item",
      "test_qms_scope.QmsScopeTests.test_every_qms_member_sees_qms_records",
      "test_devices.DeviceScopingTests.test_records_must_have_a_device"],
     []),
    ("URS-156", "Registers", "The audit and review programme schedules internal audits and "
     "management reviews at planned intervals, for a device or the whole QMS, and raises each "
     "record once as it falls due.", "M",
     ["test_qms_scope.QmsScopeTests.test_the_programme_schedules_qms_wide_reviews_and_audits"],
     []),
    ("URS-157", "Records", "A management review shows the inputs ISO 13485 5.6.2 lists, "
     "compiled from the QMS for its scope since the last review, and freezes them on the record "
     "when it is held.", "M",
     ["test_qms_scope.QmsScopeTests.test_the_input_pack_is_frozen_when_the_review_is_held",
      "test_qms_scope.QmsScopeTests.test_a_device_review_counts_only_that_device"],
     []),
    ("URS-158", "Registers", "QA or top management keep a register of QMS processes with "
     "owner, inputs and outputs, sequence and interaction, procedures, controls, measures, "
     "linked quality objectives and risk level; audit programme lines link to the process "
     "audited; management review inputs list each process with its measures.", "M",
     ["test_qms_registers.RegisterTests.test_process_register_is_kept_by_qa_and_linked_to_the_audit_programme"],
     []),
    ("URS-159", "Registers", "Infrastructure that affects quality is registered with its "
     "maintenance activity and interval. Maintenance is recorded with a signature by the person "
     "who did it, cannot be changed, and moves the next due date on; overdue maintenance is "
     "flagged.", "M",
     ["test_qms_registers.RegisterTests.test_maintenance_is_signed_and_moves_the_due_date_on",
      "test_qms_registers.RegisterTests.test_maintenance_not_done_leaves_the_item_due",
      "test_qms_registers.RegisterTests.test_register_pages"],
     []),
    ("URS-160", "Registers", "Software used in the QMS, in production and service provision, "
     "or for monitoring and measurement is registered with its intended use, risk and "
     "validation approach. QA records its validation with a signature for the version in use; "
     "a later change of version flags it for revalidation.", "H",
     ["test_qms_registers.RegisterTests.test_software_is_validated_by_qa_and_flagged_when_the_version_changes",
      "test_qms_registers.RegisterTests.test_register_pages"],
     []),
    ("URS-161", "Analysis", "The analysis page shows, for one device or the whole QMS, monthly "
     "counts of post-market reports and records, complaints and problem reports by severity, "
     "software item and version, CAPA ageing, audit findings, quality objectives and process "
     "measures.", "M",
     ["test_analysis.AnalysisTests.test_counts_and_breakdowns_follow_the_scope", "test_analysis.AnalysisTests.test_capa_ageing",
      "test_analysis.AnalysisTests.test_analysis_page"],
     []),
    ("URS-162", "Analysis", "QA sets trend thresholds (count, window, limit, rationale) for a "
     "device or every device. The daily job tells QA once when a threshold breaches; QA can "
     "then raise one CAPA for it, carrying the count and prompting the trend-reporting "
     "decision. Breaches appear in the management review input pack.", "H",
     ["test_analysis.AnalysisTests.test_only_qa_sets_thresholds",
      "test_analysis.AnalysisTests.test_a_breach_is_notified_once_and_prompts_one_capa",
      "test_analysis.AnalysisTests.test_a_qms_wide_threshold_counts_every_device_and_raises_a_qms_capa",
      "test_analysis.AnalysisTests.test_breaches_go_into_the_review_input_pack"],
     []),
    ("URS-163", "Suppliers", "Each supplier holds structured purchasing information "
     "(requirements, acceptance, supplier QMS requirements, agreement to notify changes, "
     "verification). QA records agreements with expiry dates; expired and expiring agreements "
     "are flagged.", "M",
     ["test_suppliers_competence.SupplierTests.test_agreements_are_kept_by_qa_and_flag_expiry",
      "test_suppliers_competence.SupplierTests.test_supplier_pages"],
     []),
    ("URS-164", "Suppliers", "Nonconformities and CAPAs can name the supplier involved. The "
     "supplier's performance since its last evaluation is shown and added to the signed "
     "evaluation, and the analysis page counts them by supplier.", "M",
     ["test_suppliers_competence.SupplierTests.test_performance_counts_supplier_records_and_goes_into_the_evaluation"],
     []),
    ("URS-165", "Competence", "QA or top management record the competence each role requires; "
     "competence records show the profile for their role.", "M",
     ["test_suppliers_competence.CompetenceTests.test_role_profiles_are_kept_by_qa_or_top_management"],
     []),
    ("URS-166", "Competence", "People record their own external, on-the-job and other "
     "training (QA can record anyone's); QA evaluates its effectiveness with a signature, never "
     "their own, after which the record is locked. People see only their own training "
     "records unless they are QA.", "M",
     ["test_suppliers_competence.CompetenceTests.test_training_records_and_their_effectiveness",
      "test_suppliers_competence.CompetenceTests.test_training_record_pages"],
     []),
    ("URS-167", "Vigilance", "Incidents and Field Safety Notices plan a report to the "
     "authority of each market the device is on (UK, EU, US), with deadlines from the "
     "configured rules (date aware and deadline category; working days where the rule says "
     "so). Submissions are recorded with a signature and the authority's reference, and then "
     "locked; a UK reference fills in the MHRA reference.", "H",
     ["test_submissions.SubmissionTests.test_deadlines_per_market",
      "test_submissions.SubmissionTests.test_an_incident_is_reported_in_every_market_before_it_moves_on",
      "test_submissions.SubmissionTests.test_a_trend_report_gets_the_default_deadline",
      "test_submissions.SubmissionTests.test_submission_pages"],
     []),
    ("URS-168", "Vigilance", "An Incident cannot be recorded as reported, nor a Field Safety "
     "Notice issued, until each market has a submitted report; neither closes while a "
     "submission is pending.", "H",
     ["test_submissions.SubmissionTests.test_an_incident_is_reported_in_every_market_before_it_moves_on",
      "test_submissions.SubmissionTests.test_a_field_safety_notice_notifies_each_market",
      "test_submissions.SubmissionTests.test_pending_submissions_block_closure"],
     []),
    ("URS-169", "Vigilance", "PMS Reports / PSURs are raised for devices on the EU market at "
     "the interval their class requires, need the PMS summary and benefit-risk conclusion, "
     "are approved independently, and a class III PSUR needs its submission to the notified "
     "body recorded.", "M",
     ["test_submissions.PeriodicReportTests.test_psurs_are_raised_at_the_interval_of_the_class",
      "test_submissions.PeriodicReportTests.test_a_psur_is_approved_independently_and_class_iii_needs_its_submission"],
     []),
]


def automated_test_ids():
    return {t for r in REQUIREMENTS for t in r[4]}
