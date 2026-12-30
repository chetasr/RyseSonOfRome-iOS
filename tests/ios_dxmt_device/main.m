#import <QuartzCore/CAMetalLayer.h>
#import <UIKit/UIKit.h>
#include <stdio.h>
#include <stdlib.h>

int run_bridge_test(void);
void ryse_test_set_layer(void *layer);

@interface MetalView : UIView
@end
@implementation MetalView
+ (Class)layerClass { return [CAMetalLayer class]; }
@end

@interface TestController : UIViewController
@property(strong) MetalView *metalView;
@end
@implementation TestController
- (void)loadView {
    self.view = [[UIView alloc] initWithFrame:CGRectZero];
    self.view.backgroundColor = UIColor.blackColor;
}
- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    if (self.metalView)
        return;
    MetalView *view = [[MetalView alloc] initWithFrame:self.view.bounds];
    view.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
    CAMetalLayer *layer = (CAMetalLayer *)view.layer;
    layer.contentsScale = UIScreen.mainScreen.scale;
    layer.drawableSize = CGSizeMake(self.view.bounds.size.width * UIScreen.mainScreen.scale,
                                    self.view.bounds.size.height * UIScreen.mainScreen.scale);
    [self.view addSubview:view];
    self.metalView = view;
    ryse_test_set_layer((__bridge void *)layer);
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        int status = run_bridge_test();
        fflush(stdout);
        fflush(stderr);
        NSString *dir = NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES).firstObject;
        NSString *logs = [dir stringByAppendingPathComponent:@"Logs"];
        [[NSFileManager defaultManager] createDirectoryAtPath:logs withIntermediateDirectories:YES attributes:nil error:nil];
        printf("RESULT %s\n", status ? "FAILED" : "all ok");
        fflush(stdout);
        exit(status ? 1 : 0);
    });
}
@end

@interface TestAppDelegate : UIResponder <UIApplicationDelegate>
@property(strong) UIWindow *window;
@end
@implementation TestAppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    NSString *dir = NSSearchPathForDirectoriesInDomains(NSLibraryDirectory, NSUserDomainMask, YES).firstObject;
    NSString *logs = [dir stringByAppendingPathComponent:@"Logs"];
    [[NSFileManager defaultManager] createDirectoryAtPath:logs withIntermediateDirectories:YES attributes:nil error:nil];
    NSString *path = [logs stringByAppendingPathComponent:@"RyseDxmtDevice.log"];
    freopen(path.fileSystemRepresentation, "w", stdout);
    freopen(path.fileSystemRepresentation, "a", stderr);
    setvbuf(stdout, NULL, _IONBF, 0);
    setvbuf(stderr, NULL, _IONBF, 0);
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = [TestController new];
    [self.window makeKeyAndVisible];
    return YES;
}
@end

int main(int argc, char **argv) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([TestAppDelegate class]));
    }
}
