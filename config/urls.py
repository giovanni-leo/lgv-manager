from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.templatetags.static import static
from django.urls import include, path
from django.views.generic import RedirectView
from two_factor.urls import urlpatterns as tf_urls

from core import (funds, views, views_ai, views_app, views_documents, views_fund_reports, views_funds, views_merge,
                  views_reports, views_rounds, views_users)
from core.views_auth import FundQRGeneratorView, FundSetupView
from core.admin_site import patch_admin_site

patch_admin_site(admin.site)

urlpatterns = [
    path("healthz", views.healthz, name="healthz"),
    path("robots.txt", views.robots),
    path("files/<path:path>", views.document_file, name="document_file"),
    path("i18n/", include("django.conf.urls.i18n")),
    path("favicon.ico", RedirectView.as_view(url=static("favicon.svg"), permanent=True)),
    path("account/logout/", LogoutView.as_view(), name="logout"),
    # Same URLs as two_factor's own views, matched first, to show the fund name.
    path("account/two_factor/setup/", FundSetupView.as_view()),
    path("account/two_factor/qrcode/", FundQRGeneratorView.as_view()),
    path("", include(tf_urls)),  # /account/login/, /account/two_factor/...
    path("admin/", admin.site.urls),
    path("", views_app.home, name="home"),
    path("pipeline/", views_app.pipeline, name="pipeline"),
    path("deals/new/", views_app.deal_new, name="deal_new"),
    path("deals/<int:pk>/", views_app.deal_detail, name="deal_detail"),
    path("deals/<int:pk>/stage/", views_app.deal_stage, name="deal_stage"),
    path("deals/<int:pk>/to-portfolio/", views_rounds.deal_to_portfolio, name="deal_to_portfolio"),
    path("deals/<int:pk>/participants/", views_app.participant_add, name="participant_add"),
    path("participants/<int:pk>/delete/", views_app.participant_delete, name="participant_delete"),
    path("interactions/add/", views_app.interaction_add, name="interaction_add"),
    path("fund/select/", funds.fund_select, name="fund_select"),
    path("portfolio/", views_app.portfolio, name="portfolio"),
    path("manual/", views.manual, name="manual"),
    path("documents/", views_documents.documents, name="documents"),
    path("documents/<int:pk>/view/", views_documents.document_view, name="document_view"),
    path("documents/<int:pk>/pdf/", views_documents.document_pdf, name="document_pdf"),
    path("documents/<int:pk>/thumb/", views_documents.document_thumb, name="document_thumb"),
    path("documents/<int:pk>/media/", views_documents.document_media, name="document_media"),
    path("documents/<int:pk>/zip/<int:index>/", views_documents.document_zip_entry, name="document_zip_entry"),
    path("documents/change/", views_documents.documents_bulk_edit, name="documents_bulk_edit"),
    path("documents/<int:pk>/details/", views_documents.document_details, name="document_details"),
    path("documents/trash/", views_documents.documents_trash, name="documents_trash"),
    path("documents/restore/", views_documents.documents_restore, name="documents_restore"),
    path("documents/purge/", views_documents.documents_purge, name="documents_purge"),
    path("documents/ask/", views_documents.document_ask, name="document_ask"),
    path("documents/upload/", views_documents.document_upload, name="document_upload"),
    path("documents/<int:pk>/file/", views_documents.document_file, name="document_file_one"),
    path("documents/file-suggested/", views_documents.documents_file_suggested, name="documents_file_suggested"),
    path("settings/", views_documents.filing_settings, name="filing_settings"),
    path("documents/questions/", views_documents.document_questions, name="document_questions"),
    path("documents/questions/<int:pk>/remove/", views_documents.document_question_remove,
         name="document_question_remove"),
    path("documents/ask/<int:pk>/", views_documents.document_answer, name="document_answer"),
    path("companies/<int:pk>/", views_app.company_detail, name="company_detail"),
    path("companies/<int:pk>/merge/", views_merge.company_merge, name="company_merge"),
    path("funds/", views_funds.fund_list, name="fund_list"),
    path("users/", views_users.user_list, name="user_list"),
    path("users/add/", views_users.user_add, name="user_add"),
    path("users/<int:pk>/", views_users.user_save, name="user_save"),
    path("users/<int:pk>/reset-2fa/", views_users.user_reset_two_factor, name="user_reset_two_factor"),
    path("funds/new/", views_funds.fund_edit, name="fund_new"),
    path("funds/<int:pk>/", views_funds.fund_edit, name="fund_edit"),
    path("reports/", views_reports.reports_overview, name="reports"),
    path("fund-reports/", views_fund_reports.fund_reports, name="fund_reports"),
    path("fund-reports/start/", views_fund_reports.fund_report_start, name="fund_report_start"),
    path("fund-reports/<int:pk>/", views_fund_reports.fund_report, name="fund_report"),
    path("fund-reports/<int:pk>/template/", views_fund_reports.fund_report_template, name="fund_report_template"),
    path("fund-reports/<int:pk>/word/", views_fund_reports.fund_report_word, name="fund_report_word"),
    path("companies/<int:company_pk>/report-request/", views_reports.report_request, name="report_request"),
    path("companies/<int:company_pk>/report-request/mark/", views_reports.report_mark, name="report_mark"),
    path("companies/<int:company_pk>/cap-table-detail/", views_rounds.set_cap_table_detail,
         name="company_cap_table_detail"),
    path("companies/<int:company_pk>/rounds/new/", views_rounds.record_round_view, name="record_round"),
    path("s/<str:kind>/<int:pk>/<str:name>/", views_app.section, name="section"),
    path("companies/<int:company_pk>/cap-table/read/", views_ai.cap_table_read, name="cap_table_read"),
    path("companies/<int:company_pk>/suggestions/", views_ai.suggestions_card, name="suggestions_card"),
    path("companies/<int:company_pk>/research/", views_ai.research_start, name="research_start"),
    path("companies/<int:company_pk>/suggestions/<str:action>-all/", views_ai.suggestions_decide_all,
         name="suggestions_decide_all"),
    path("suggestions/<int:pk>/<str:action>/", views_ai.suggestion_decide, name="suggestion_decide"),
    path("inbox/", views_ai.inbox, name="inbox"),
    path("inbox/<int:pk>/reprocess/", views_ai.inbox_reprocess, name="inbox_reprocess"),
    path("inbox/<int:pk>/route/", views_ai.inbox_route, name="inbox_route"),
]
