import java.lang.reflect.Method;

import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;

/**
 * JUnit 4 counterpart of FlakyRunner: runs tests in one JVM, in the given order, inside one traced segment of the
 * EFL Java agent (when present). usage: FlakyRunner4 <Class#method | Class> ... ; result = that of the last argument.
 */
public final class FlakyRunner4 {
    public static void main(String[] args) throws Exception {
        Method begin = null, end = null, finish = null;
        try {
            Class<?> rt = Class.forName("org.efl.defects4j.agent.TraceRuntime", true, null);
            begin = rt.getMethod("beginTest", int.class);
            end = rt.getMethod("endTest");
            finish = rt.getMethod("finish");
        } catch (ClassNotFoundException e) {
            // untraced run
        }
        if (begin != null) begin.invoke(null, 0);
        Result r = null;
        for (String a : args) {
            String[] cm = a.split("#", 2);
            try {
                Class<?> cls = Class.forName(cm[0], false, FlakyRunner4.class.getClassLoader());
                Request req = cm.length == 2 ? Request.method(cls, cm[1]) : Request.aClass(cls);
                r = new JUnitCore().run(req);
            } catch (Throwable e) {  // a predecessor that cannot be loaded or run is skipped
                r = null;
            }
        }
        if (end != null) { end.invoke(null); finish.invoke(null); }
        if (r == null || r.getRunCount() == 0 && r.getFailureCount() == 0) {
            System.out.println("RESULT\tU\tnot_found");
            System.exit(2);
        }
        if (r.getFailureCount() > 0) {
            String msg = String.valueOf(r.getFailures().get(0).getException()).replace('\n', ' ').replace('\t', ' ');
            if (msg.contains("No tests found matching")) {
                System.out.println("RESULT\tU\tnot_found");
                System.exit(2);
            }
            System.out.println("RESULT\tF\t" + msg.substring(0, Math.min(300, msg.length())));
        } else {
            System.out.println("RESULT\tP");
        }
        System.out.flush();
        System.exit(0);
    }
}
