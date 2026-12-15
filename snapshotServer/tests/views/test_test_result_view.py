'''
Created on 26 juil. 2017

@author: worm
'''
import os
import json

from snapshotServer.models import StepResult, Snapshot, TestSession, \
    TestCaseInSession, Error
from snapshotServer.tests import SnapshotTestCase

from django.conf import settings
from django.urls.base import reverse
from django.test.client import Client
from django.db.models import Q
from django.contrib.auth.models import Permission

from variableServer.models import Application, TestEnvironment


class TestTestResultView(SnapshotTestCase):
    fixtures = ['test_result/testresult_commons.yaml',
                'test_result/testresult_ok.yaml',
                'test_result/testresult_ko.yaml',
                'test_result/test_result_snapshot_comparison.yaml']
    dataDir = 'snapshotServer/tests/data/'
    media_dir = settings.MEDIA_ROOT + os.sep + 'documents'

    def setUp(self):
        super().setUp()

        # be sure permission for application / environment is created
        Application.objects.get(pk=1).save()
        Application.objects.get(pk=2).save()
        TestEnvironment.objects.get(pk=1).save()
        TestEnvironment.objects.get(pk=2).save()

    def test_report_result_security_not_authenticated(self):
        """
        Check that with security enabled, we cannot access view without authentication
        """
        response = Client().get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))

        # check we are redirected to login
        self.assertEqual(302, response.status_code)
        self.assertEqual("/accounts/login/?next=/snapshot/testResults/result/1/", response.url)

    def test_report_result_security_authenticated_no_permission_on_application(self):
        """
        Check that with 
        - security enabled
        - no permission on requested application
        We cannot view result => error page displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp2')))
        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_report_result_security_authenticated_with_permission_on_application(self):
        """
        Check that with
        - security enabled
        - permission on requested application
        We can view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))
        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(200, response.status_code)


    def test_report_result_security_authenticated_with_permission_on_environment(self):
        """
        Check that with
        - security enabled
        - permission on requested environment
        We can view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_environment_DEV')))
        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(200, response.status_code)


    def test_report_result_security_authenticated_with_permission_on_other_environment(self):
        """
        Check that with
        - security enabled
        - permission on other environment
        We cannot view result
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_environment_PROD')))
        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_report_result_security_authenticated_with_permission_object_not_found(self):
        """
        Check that with
        - security enabled
        - permission on requested application
        We get 403 because neither target can be resolved
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))
        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 909}))

        # check we have no permission to view the report
        self.assertEqual(403, response.status_code)


    def test_report_result_ok(self):
        """
        Test that step results are returned for our test
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(len(response.context['object_list']), 4)

        # check order of steps
        self.assertEqual(list(response.context['object_list'])[0], StepResult.objects.get(pk=1))
        self.assertEqual(list(response.context['object_list'])[1], StepResult.objects.get(pk=2))
        self.assertEqual(list(response.context['object_list'])[2], StepResult.objects.get(pk=3))
        self.assertEqual(list(response.context['object_list'])[3], StepResult.objects.get(pk=4))
        self.assertEqual(response.context['currentTest'].id, 1)
        self.assertEqual(response.context['testCaseId'], "1")
        self.assertIsNone(response.context['snapshotComparisonResult'])  # no snapshots to compare
        self.assertEqual(response.context['status'], "SUCCESS")
        self.assertEqual(response.context['browserOrApp'], "Firefox")
        self.assertEqual(response.context['applicationType'], "Browser")
        self.assertEqual(response.context['stacktrace'], [''])
        self.assertEqual(response.context['logs'],
                         [' INFO  2023-10-25 14:53:50,941 [TestNG-test=jenkins-1] SeleniumRobotTestListener: Start method loginInvalid\r',
                          'INFO  2023-10-25 14:54:50,941 [TestNG-test=jenkins-1] SeleniumRobotTestListener: Finished method loginInvalid'])
        self.assertEqual(response.context['lastStepDetails'], json.loads(StepResult.objects.get(pk=4).stacktrace))

        # check content
        html = self.remove_spaces(response.rendered_content)

        ## details table
        self.assertTrue(
            """<table class="table table-bordered table-sm"><tr><th style="width: 20%">Application type</th><td>Browser</td></tr><tr><th>Application</th><td>Firefox</td></tr><tr><th>Grid node</th><td>None</td></tr>""" in html)
        ## links to last state
        self.assertTrue('<th>Issue</th><td><a href="https://jiraserver/PROJECT/PRO-1">Issue</a></td></tr>'
                        "<tr><th>Some information</th><td>some text</td></tr>"
                        '<tr><th>Last State</th><td><a href="/snapshot/api/file/90/download/"><i class="fas fa-file-image" aria-hidden="true"></i></a>'
                        '<a href="/snapshot/api/file/91/download/"><i class="fas fa-video" aria-hidden="true"></i></a>' in html)
        ## steps / sub-steps
        self.assertTrue(
            '<div class="box success"><!-- Step result 1 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-1" aria-expanded="false" aria-controls="box-body-1">'
            '<i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">openPage with args: (https://jenkins/jenkins/, )  - 0.7 secs</span><span><i class="fas fa-file-video"></i>0.005 s</span>' in html)
        self.assertTrue(
            """<div class="message-conf"><span class="stepTimestamp mr-1">14:53:58.815</span>Opening page LoginPage""" in html)
        self.assertTrue(
            """<div class="message-conf"><span class="stepTimestamp mr-1">14:53:58.816</span>setWindowToRequestedSize on on page LoginPage""" in html)
        self.assertTrue(
            """<div class="message-conf"><span class="stepTimestamp mr-1">14:53:58.816</span>maximizeWindow on on page LoginPage""" in html)
        self.assertTrue(
            """<div class="box success"><!-- Step result 2 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-2" aria-expanded="false" aria-controls="box-body-2"><i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">loginInvalid with args: (foo, bar, )  - 2.0 secs</span><span><i class="fas fa-file-video"></i>1.171 s</span>""" in html)
        ### sub-step inside step
        self.assertTrue(
            """<ul><li><div class="message-conf"><span class="stepTimestamp mr-1">14:54:01.41</span>click on ButtonElement check, by={By.name: check}""" in html)
        self.assertTrue(
            '<div class="box success"><!-- Step result 3 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-3" aria-expanded="false" aria-controls="box-body-3">'
            '<i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">getErrorMessage   - 5.0 secs</span><span><i class="fas fa-file-video"></i>3.508 s</span>' in html)
        self.assertTrue(
            """<div class="box success"><!-- Step result 4 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-4" aria-expanded="false" aria-controls="box-body-4"><i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">Test end  - 0.2 secs</span><span><i class="fas fa-file-video"></i>9.2 s</span>""" in html)
        ## pictures on steps
        self.assertTrue(
            '''<a href="#" onclick="$('#imagepreview').attr('src', $('#88').attr('src'));$('#imagemodal').modal('show');"><img id="88" src="/snapshot/api/file/88/download/" style="width: 300px"></a></div></div><div class="text-center">drv:main:Current Window: S&#x27;identifier [Jenkins]</div>'''
            '<div class="text-center font-weight-lighter"><a href="https://jenkins/login?from=%2Fjenkins%2F" target=url>URL</a>' in html)
        ## log value on step
        self.assertTrue(
            '<table class="table table-bordered table-sm"><tr><th style="width:15%">Key</th><th style="width:60%">Message</th><th style="width:25%">Value</th></tr>'
            '<tr><td><div class="message-conf"><span class="stepTimestamp mr-1"></span>key' in html)
        ## snapshot comparison is not displayed
        self.assertFalse('Snapshot comparison' in html)
        ## files available
        self.assertTrue("""Video capture:<a href="/snapshot/api/file/91/download/">file</a>""" in html)
        self.assertTrue("""Network capture "main" browser:<a href="/snapshot/api/file/92/download/">HAR file</a>""" in html)
        ## no description in details table
        self.assertFalse("""<th>Description</th>""" in html)
        self.assertFalse("""<th>Started by</th>""" in html)


    def test_report_result_ko(self):
        """
        Check when step is KO
        . last step in red
        . failed step in red
        . error message displayed
        . reference picture is displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        self.assertEqual(len(response.context['object_list']), 4)
        self.assertEqual(response.context['status'], "FAILURE")

        html = self.remove_spaces(response.rendered_content)

        # a step in error has the right class
        self.assertTrue(
            '<div class="box failed"><!-- Step result 13 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-13" aria-expanded="false" aria-controls="box-body-13">'
            '<i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">❌getErrorMessage&lt;&gt;   - 5.0 secs</span><span><i class="fas fa-file-video"></i>4.35 s</span>' in html)
        self.assertTrue(
            '<div class="box failed"><!-- Step result 14 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-14" aria-expanded="false" aria-controls="box-body-14">'
            '<i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">❌Test end  - 0.2 secs</span><span><i class="fas fa-file-video"></i>10.519 s</span>' in html)

        # error message
        ## in header
        self.assertTrue(
            '<tr><th>Last State</th><td><a class="errorTooltip" tabindex="0" data-bs-trigger="focus" data-bs-toggle="popover" title="Exception" data-bs-content="Browsermob proxy (captureNetwork option) is only compatible with DIRECT and &lt;MANUAL&gt;"><i class="fas fa-file-alt" aria-hidden="true"></i></a></td></tr>' in html)
        ## on last step
        self.assertTrue(
            '<div class="message-log message-conf"><span class="stepTimestamp mr-1"></span>Test is KO with error: class java.lang.AssertionError: expected [false] but &lt;&gt; found [true]' in html)
        ## error message on step
        self.assertTrue(
            """<div class="message-error message-conf"><span class="stepTimestamp mr-1"></span>!!!FAILURE ALERT!!! - Assertion Failure: expected [false] but found [true]""" in html)
        ## assertion check displayed
        self.assertTrue(
            """<div class="message-error message-conf"><span class="stepTimestamp mr-1"></span>Check: verification of value</div>""" in html)

        # reference snapshot
        self.assertTrue(
            '''<div class="message-snapshot col"><div class="message-snapshot col"><div class="text-center"><a href="#" onclick="$('#imagepreview').attr('src', $('#108').attr('src'));$('#imagemodal').modal('show');">'''
            '<img id="108" src="/snapshot/api/file/108/download/" style="width: 300px"></a></div></div><div class="text-center">Step beginning state</div>' in html)
        self.assertTrue(
            '''<div class="message-snapshot col"><div class="message-snapshot col"><div class="text-center"><a href="#" onclick="$('#imagepreview').attr('src', $('#109').attr('src'));$('#imagemodal').modal('show');">'''
            '<img id="109" src="/snapshot/api/file/109/download/" style="width: 300px"></a></div></div><div class="text-center">Valid-reference</div>' in html)


    def test_report_result_encoding(self):
        """
        Check errors / messages / assertions are encoded
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        self.assertEqual(len(response.context['object_list']), 4)
        self.assertEqual(response.context['status'], "FAILURE")

        html = self.remove_spaces(response.rendered_content)

        # step is encoded
        self.assertTrue("""<span class="step-title">❌getErrorMessage&lt;&gt;""" in html)

        # error message is encoded
        self.assertTrue(
            """<div class="message-error">class java.lang.AssertionError: expected [false] but &lt;_&gt; found [true]</div>""" in html)

        # actions are encoded
        self.assertTrue(
            """<span class="stepTimestamp mr-1"></span>Test is KO with error: class java.lang.AssertionError: expected [false] but &lt;&gt; found [true]""" in html)

        # logs are encoded
        self.assertTrue(
            """<div>INFO  2023-10-25 14:53:50,941 [TestNG-test=jenkins-1] SeleniumRobotTestListener: Start method loginInvalid &lt;;&gt;""" in html)

        # last state is encoded
        self.assertTrue(
            """data-bs-toggle="popover" title="Exception" data-bs-content="Browsermob proxy (captureNetwork option) is only compatible with DIRECT and &lt;MANUAL&gt;""" in html)


    def test_report_with_snapshot_comparison_ok_display_only(self):
        """
        Test the case where snapshot comparison is active, but comparison behaviour is 'DISPLAY_ONLY'
        . an additional step giving snapshot comparison result should be present
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=2)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'DISPLAY_ONLY'
        session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(response.context['status'], "SUCCESS")

        html = self.remove_spaces(response.rendered_content)

        self.assertTrue(
            '<div class="box success"><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-snapshot-comparison" aria-expanded="false" aria-controls="box-body-snapshot-comparison"><i class="fa-solid fa-angle-right collapse-icon"></i></button>Snapshot comparison' in html)
        self.assertTrue(
            '<i class="fas fa-file-video"></i>1.171 s<i class="fa-solid fa-code-compare font-success"></i>' in html)  # check icon is present when comparison is done in step
        self.assertEqual(html.count('fa-solid fa-code-compare'), 1, "Only one icon of image comparison should be present")
        self.assertTrue('Snapshot comparison OK' in html)


    def test_report_with_snapshot_comparison_ko_display_only(self):
        """
        Test the case where snapshot comparison is active, but comparison behaviour is 'DISPLAY_ONLY'
        Even if comparison is KO, result should not be modified
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=3)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'DISPLAY_ONLY'
        session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(response.context['status'], "SUCCESS")

        html = self.remove_spaces(response.rendered_content)

        # result is OK, but snapshot comparison step is KO
        self.assertTrue('<div class="box failed"><div class="box-header with-border">'
                        '<button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-snapshot-comparison" aria-expanded="false" aria-controls="box-body-snapshot-comparison"><i class="fa-solid fa-angle-right collapse-icon"></i></button>Snapshot comparison' in html)
        self.assertTrue(
            '<i class="fas fa-file-video"></i>1.171 s<i class="fa-solid fa-code-compare font-failed"></i>' in html)  # check icon is present when comparison is done in step
        self.assertEqual(html.count('fa-solid fa-code-compare'), 1, "Only one icon of image comparison should be present")
        self.assertTrue('Snapshot comparison KO' in html)


    def test_report_with_snapshot_comparison_ko_change_test_result(self):
        """
        Test the case where snapshot comparison is active, but comparison behaviour is 'CHANGE_TEST_RESULT'
        Comparison is KO, result should be modified
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=3)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'CHANGE_TEST_RESULT'
        session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(response.context['status'], "FAILURE")

        html = self.remove_spaces(response.rendered_content)
        self.assertTrue(
            '<div class="box failed"><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-snapshot-comparison" aria-expanded="false" aria-controls="box-body-snapshot-comparison"><i class="fa-solid fa-angle-right collapse-icon"></i></button>Snapshot comparison' in html)
        self.assertTrue('Snapshot comparison KO' in html)


    def test_report_with_snapshot_comparison_error_change_test_result(self):
        """
        Test the case where snapshot comparison is active, but comparison behaviour is 'CHANGE_TEST_RESULT'
        Comparison is in error, result should not be modified
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=4)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'CHANGE_TEST_RESULT'
        session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(response.context['status'], "SUCCESS")

        html = self.remove_spaces(response.rendered_content)
        # no snapshot comparison step should be present as there was an error
        self.assertFalse('Snapshot comparison' in html)


    def test_report_with_grid_node(self):
        """
        Check that when grid node information is available, it's displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        test_case_in_session = TestCaseInSession.objects.get(pk=1)
        test_case_in_session.gridNode = "mynode.domain.com"
        test_case_in_session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        # details table
        self.assertTrue(
            """<table class="table table-bordered table-sm"><tr><th style="width: 20%">Application type</th><td>Browser</td></tr><tr><th>Application</th><td>Firefox</td></tr><tr><th>Grid node</th><td>mynode.domain.com</td></tr>""" in html)

    def test_report_with_network_errors(self):
        """
        Check that when a step has network errors stored in StepResult.networkErrors, the red network icon is
        displayed, with the corresponding messages available for the modal (shown on click)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_result = StepResult.objects.get(pk=1)
        step_result.networkErrors = [
            {'url': 'https://myapp/api/data', 'status': 404, 'statusText': 'Not Found'},
        ]
        step_result.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        # icon must be inside the step-title span, right after video icon
        self.assertIn(
            '<i class="fas fa-file-video"></i>0.005 s<i class="fa-solid fa-network-wired" style="color:red;cursor:pointer;" title="Network errors detected" data-bs-toggle="modal" data-bs-target="#networkErrorsModal" data-step-id="1"></i>',
            html)
        # error data must be inside the box-body of the same step (id=1), with error details
        self.assertIn(
            '<div class="box-body collapse" id="box-body-1"><div id="network-errors-data-1" '
            'style="display:none"><div>https://myapp/api/data - status 404 Not Found</div></div>',
            html)

    def test_report_without_network_errors(self):
        """
        Check that when a step has no network error, the network errors icon is not displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        self.assertNotIn('fa-network-wired', html)
        self.assertNotIn('id="network-errors-data-', html)

    def test_report_with_network_slowness(self):
        """
        Check that when a step has a network slowness message stored in StepResult.networkSlowness, the turtle
        icon is displayed, and the stored message is available for the modal (shown on click)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_result = StepResult.objects.get(pk=1)
        step_result.networkSlowness = "XHR load time on step 'step 1' is abnormally high: 5000.00 ms"
        step_result.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        # icon must be inside the step-title span, right after video icon, for step 1
        self.assertIn(
            '<i class="fas fa-file-video"></i>0.005 s<span class="network-slowness-icon" style="cursor:pointer;" title="Network slowness detected" data-bs-toggle="modal" data-bs-target="#networkSlownessModal" data-step-id="1">&#128034;</span>',
            html)
        # slowness message must be inside the box-body of the same step (id=1)
        self.assertIn(
            '<div class="box-body collapse" id="box-body-1"><div id="network-slowness-data-1" '
            'style="display:none">XHR load time on step &#x27;step 1&#x27; is abnormally high: 5000.00 ms</div>',
            html)

    def test_report_without_network_slowness(self):
        """
        Check that when a step has no network slowness message, the turtle icon is not displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        self.assertNotIn('network-slowness-icon', html)
        self.assertNotIn('id="network-slowness-data-', html)


    def test_report_with_step_in_warning(self):
        """
        Check that if a step is in warning, it has the right color
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        test_case_in_session = TestCaseInSession.objects.get(pk=11)
        test_case_in_session.testSteps.set([11, 12, 15, 14])
        test_case_in_session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        html = self.remove_spaces(response.rendered_content)
        print(html)
        self.assertTrue(
            """<div class="box warning"><!-- Step result 15 --><div class="box-header with-border"><button type="button" class="btn btn-box-tool collapsed" data-bs-toggle="collapse" data-bs-target="#box-body-15" aria-expanded="false" aria-controls="box-body-15"><i class="fa-solid fa-angle-right collapse-icon"></i></button><span class="step-title">getErrorMessage warn  - 5.0 secs</span><span><i class="fas fa-file-video"></i>4.35 s</span>""" in html)


    def test_report_with_error_cause(self):
        """
        Check error cause is displayed with friendly message and analysis error
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        error = Error(stepResult=StepResult.objects.get(pk=13),
                      action="getErrorMessage<>",
                      element="element",
                      exception="java.lang.AssertionError",
                      errorMessage="class java.lang.AssertionError: expected [false] but <> found [true]",
                      cause="application",
                      causedBy="step_assertion_error",
                      causeDetails="error",
                      causeAnalysisErrors="some error in analysis")
        error.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        html = self.remove_spaces(response.rendered_content)
        self.assertTrue('<th>caused details_0</th>'
                        '<td><span style="width: 95%; display: inline-block" class="error-cause">Assertion on step &#x27;getErrorMessage&lt;&gt;&#x27;: error</span>'
                        '<span><a onclick="runErrorAnalysis(11)"><i class="fa-solid fa-arrows-rotate"></i>'
                        '<a class="analysis-errors" tabindex="0" data-bs-trigger="focus" data-bs-toggle="popover" title="Analysis Errors" data-bs-content="some error in analysis"><i class="fas fa-file-alt" aria-hidden="true"></i></a></span></td>' in html)


    def test_report_with_error_cause_no_analysis_error(self):
        """
        Check error cause is displayed with friendly message
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        error = Error(stepResult=StepResult.objects.get(pk=13),
                      action="getErrorMessage<>",
                      element="element",
                      exception="java.lang.AssertionError",
                      errorMessage="class java.lang.AssertionError: expected [false] but <> found [true]",
                      cause="application",
                      causedBy="step_assertion_error",
                      causeDetails="error")
        error.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        html = self.remove_spaces(response.rendered_content)
        self.assertTrue('<th>caused details_0</th>'
                        '<td><span style="width: 95%; display: inline-block" class="error-cause">Assertion on step &#x27;getErrorMessage&lt;&gt;&#x27;: error</span>'
                        '<span><a onclick="runErrorAnalysis(11)"><i class="fa-solid fa-arrows-rotate"></i>'
                        '<a class="analysis-errors" tabindex="0" data-bs-trigger="focus" data-bs-toggle="popover" title="Analysis Errors" data-bs-content="No error"><i class="fas fa-file-alt" aria-hidden="true"></i></a></span></td>' in html)


    def test_report_with_description(self):
        """
        Check test description is displayed, and special characters are escaped
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        test_case_in_session = TestCaseInSession.objects.get(pk=1)
        test_case_in_session.description = """Some extra test
    <param1> <param2>
    ;&nbsp;"""
        test_case_in_session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        self.assertTrue("""<th>Description</th><td>Some extra test""" in html)
        self.assertTrue("""&lt;param1&gt; &lt;param2&gt;""" in html)
        self.assertTrue(""";&amp;nbsp;</td>""" in html)


    def test_report_with_started_by(self):
        """
        Check "started by" is displayed
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        test_case_in_session = TestCaseInSession.objects.get(pk=1)
        test_case_in_session.session.startedBy = """http://myTestLauncher/foo/bar?test=test1&param=1"""
        test_case_in_session.session.save()

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 1}))
        html = self.remove_spaces(response.rendered_content)

        self.assertTrue(
            """<tr><th>Started by</th><td><a href=http://myTestLauncher/foo/bar?test=test1&amp;param=1>http://myTestLauncher/foo/bar?test=test1&amp;param=1</a></td></tr>""" in html)


    def test_report_message_style(self):
        """
        Check style of message is set (success, error, warning, ...)
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        self.assertEqual(len(response.context['object_list']), 4)
        self.assertEqual(response.context['status'], "FAILURE")

        html = self.remove_spaces(response.rendered_content)

        # messages
        self.assertTrue(
            '<div class="message-log message-conf"><span class="stepTimestamp mr-1"></span>Test is KO with error: class java.lang.AssertionError: expected [false] but &lt;&gt; found [true]' in html)
        self.assertTrue(
            """<div class="message-error message-conf"><span class="stepTimestamp mr-1"></span>!!!FAILURE ALERT!!! - Assertion Failure: expected [false] but found [true]""" in html)
        self.assertTrue(
            """<div class="message-warning message-conf"><span class="stepTimestamp mr-1"></span>[NOT RETRYING] max retry count (0) reached""" in html)
        self.assertTrue(
            """<div class="message-info message-conf"><span class="stepTimestamp mr-1"></span>Video file copied to videoCapture.avi""" in html)


    def test_stacktraceExists(self):
        """
        Test that step results are returned for our test
        """

        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultView', kwargs={'test_case_in_session_id': 11}))
        self.assertEqual(len(response.context['object_list']), 4)
        self.assertEqual(len(response.context['stacktrace']), 2)
        self.assertTrue('line1' in response.context['stacktrace'][0])

    # Tests
    # - no logs available
    # - cannot load step details

    # testStepAnnotationWithError
    # testStepAnnotationWithErrorNoDetails
    # testStepAnnotationNoErrors
    # testStepAnnotationNoErrorCause


class TestTestResultStatusView(SnapshotTestCase):
    """
    Tests for the AJAX endpoint refreshing the header and global status boxes of the test result page,
    used to dynamically reflect a snapshot comparison result change (exclude zones update, reference change)
    without a full page reload.
    """
    fixtures = ['test_result/testresult_commons.yaml',
                'test_result/testresult_ok.yaml',
                'test_result/testresult_ko.yaml',
                'test_result/test_result_snapshot_comparison.yaml']
    dataDir = 'snapshotServer/tests/data/'
    media_dir = settings.MEDIA_ROOT + os.sep + 'documents'

    def setUp(self):
        super().setUp()

        Application.objects.get(pk=1).save()
        Application.objects.get(pk=2).save()
        TestEnvironment.objects.get(pk=1).save()
        TestEnvironment.objects.get(pk=2).save()

    def test_status_security_not_authenticated(self):
        """
        Check that with security enabled, we cannot access the view without authentication
        """
        response = Client().get(reverse('testResultStatusView', kwargs={'test_case_in_session_id': 1}))

        self.assertEqual(302, response.status_code)
        self.assertEqual("/accounts/login/?next=/snapshot/testResults/result/1/status/", response.url)

    def test_status_without_snapshot_comparison(self):
        """
        Check that returned header and global status fragments reflect the test execution status when snapshot
        comparison is not active for the session
        """
        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        response = client.get(reverse('testResultStatusView', kwargs={'test_case_in_session_id': 1}))
        self.assertEqual(200, response.status_code)
        data = response.json()

        header_html = self.remove_spaces(data['header'])
        global_status_html = self.remove_spaces(data['globalStatus'])

        self.assertIn('header-success', header_html)
        self.assertNotIn('Snapshot comparison', global_status_html)
        self.assertIn('<div class="box  success ">', global_status_html)

    def test_status_with_snapshot_comparison_display_only_ko(self):
        """
        Check that when snapshot comparison behaviour is 'DISPLAY_ONLY', the 'Snapshot comparison' box reflects
        the KO comparison result, but the header and 'Execution logs' box still reflect the (unchanged)
        execution status
        """
        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=3)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'DISPLAY_ONLY'
        session.save()

        response = client.get(reverse('testResultStatusView', kwargs={'test_case_in_session_id': 1}))
        data = response.json()

        header_html = self.remove_spaces(data['header'])
        global_status_html = self.remove_spaces(data['globalStatus'])

        # execution status is unchanged
        self.assertIn('header-success', header_html)
        # snapshot comparison box is present and shows KO
        self.assertIn('Snapshot comparison KO', global_status_html)
        self.assertIn('<div class="box failed">', global_status_html)
        # execution logs box still reflects the (unchanged) SUCCESS status
        self.assertIn('<div class="box  success ">', global_status_html)

    def test_status_with_snapshot_comparison_change_test_result_ko(self):
        """
        Check that when snapshot comparison behaviour is 'CHANGE_TEST_RESULT' and comparison is KO, both the
        header and the 'Execution logs' box reflect the new 'FAILURE' status
        """
        user, client = self._create_and_authenticate_user_with_permissions(Permission.objects.filter(
            Q(codename='can_view_results_application_myapp')))

        step_snapshot = Snapshot.objects.get(pk=3)
        step_snapshot.stepResult = StepResult.objects.get(pk=2)
        step_snapshot.save()

        session = TestSession.objects.get(pk=1)
        session.compareSnapshot = True
        session.compareSnapshotBehaviour = 'CHANGE_TEST_RESULT'
        session.save()

        response = client.get(reverse('testResultStatusView', kwargs={'test_case_in_session_id': 1}))
        data = response.json()

        header_html = self.remove_spaces(data['header'])
        global_status_html = self.remove_spaces(data['globalStatus'])

        # header now shows failure, even though test execution itself was successful
        self.assertIn('header-failed', header_html)
        self.assertNotIn('header-success', header_html)
        self.assertIn('Snapshot comparison KO', global_status_html)
        # execution logs box is displayed as failed too
        self.assertNotIn('<div class="box  success ">', global_status_html)
