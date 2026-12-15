import java.lang.reflect.Method;

import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.listeners.TestExecutionSummary;

import static org.junit.platform.engine.discovery.DiscoverySelectors.selectClass;
import static org.junit.platform.engine.discovery.DiscoverySelectors.selectMethod;
import static org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder.request;

/**
 * Runs JUnit 5 tests in one JVM, in the given order, inside one traced segment of the EFL Java agent
 * (when the agent is present; without it the tests just run).
 * usage: FlakyRunner <Class#method | Class> ... ; the reported result is that of the LAST argument:
 * "RESULT\tP" or "RESULT\tF\t<exception>"; exit code 0 either way (2 = last test not found).
 */
public final class FlakyRunner {
    public static void main(String[] args) throws Exception {
        Method begin = null, end = null, finish = null;
        try {  // the agent appends its runtime to the bootstrap class path; resolve it there, as TestRunner does
            Class<?> rt = Class.forName("org.efl.defects4j.agent.TraceRuntime", true, null);
            begin = rt.getMethod("beginTest", int.class);
            end = rt.getMethod("endTest");
            finish = rt.getMethod("finish");
        } catch (ClassNotFoundException e) {
            // untraced run
        }
        Launcher launcher = LauncherFactory.create();
        if (begin != null) begin.invoke(null, 0);
        TestExecutionSummary s = null;
        for (String a : args) {
            LauncherDiscoveryRequest req = request().selectors(a.contains("#") ? selectMethod(a) : selectClass(a)).build();
            SummaryGeneratingListener listener = new SummaryGeneratingListener();
            launcher.execute(req, listener);
            s = listener.getSummary();
        }
        if (end != null) { end.invoke(null); finish.invoke(null); }
        if (s.getTestsFoundCount() == 0) {
            System.out.println("RESULT\tU\tnot_found");
            System.exit(2);
        }
        if (s.getTotalFailureCount() > 0) {
            Throwable t = s.getFailures().get(0).getException();
            String msg = String.valueOf(t).replace('\n', ' ').replace('\t', ' ');
            System.out.println("RESULT\tF\t" + msg.substring(0, Math.min(300, msg.length())));
        } else {
            System.out.println("RESULT\tP");
        }
        System.out.flush();
        System.exit(0);
    }
}
