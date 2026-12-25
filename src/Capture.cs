using System.Runtime.InteropServices;
using Windows.Graphics.Capture;
using Windows.Graphics.DirectX;
using Windows.Graphics.DirectX.Direct3D11;
using SoftwareBitmap=Windows.Graphics.Imaging.SoftwareBitmap;
using System.Windows.Media.Imaging;
using System.Windows.Media;
using System.Windows;
using System.IO;
using System.Runtime.InteropServices.WindowsRuntime;
using static Native;

sealed class Capture:IDisposable {
 [DllImport("d3d11")] static extern int D3D11CreateDevice(nint adapter,int type,nint soft,uint flags,nint levels,uint count,uint sdk,out nint dev,out int level,out nint context);
 [DllImport("d3d11")] static extern int CreateDirect3D11DeviceFromDXGIDevice(nint obj,out nint device);
 [DllImport("combase",CharSet=CharSet.Unicode)] static extern int WindowsCreateString(string value,int length,out nint h);
 [DllImport("combase")] static extern int WindowsDeleteString(nint h);
 [DllImport("combase")] static extern int RoGetActivationFactory(nint name,in Guid iid,out nint p);
 static void Check(int hr)=>Marshal.ThrowExceptionForHR(hr);
 static IDirect3DDevice MakeDevice(){
    Check(D3D11CreateDevice(0,1,0,32,0,0,7,out var dev,out _,out var ctx));
    nint dx=0,raw=0;
    try{
       var id=new Guid("54ec77fa-1377-44e6-8c32-88fd5f44c84c");
       Check(Marshal.QueryInterface(dev,in id,out dx));
       Check(CreateDirect3D11DeviceFromDXGIDevice(dx,out raw));
       return WinRT.MarshalInterface<IDirect3DDevice>.FromAbi(raw);
    } finally{foreach(var p in new[]{dev,ctx,dx,raw})if(p!=0)Marshal.Release(p);}
 }
 static unsafe GraphicsCaptureItem Item(nint h){
    var name="Windows.Graphics.Capture.GraphicsCaptureItem";
    Check(WindowsCreateString(name,name.Length,out var s));
    nint factory=0,raw=0;
    try{
       Check(RoGetActivationFactory(s,new Guid("3628e81b-3cac-4c60-b7f4-23ce0e0c3356"),out factory));
       var iid=new Guid("79c3f95b-31f7-4ec2-a464-632ef5d30760");
       var create=(delegate* unmanaged[Stdcall]<nint,nint,Guid*,nint*,int>)(*(nint**)factory)[3];
       Check(create(factory,h,&iid,&raw));
       return GraphicsCaptureItem.FromAbi(raw);
    }finally{WindowsDeleteString(s);if(raw!=0)Marshal.Release(raw);if(factory!=0)Marshal.Release(factory);}
 }
 readonly IDirect3DDevice device;
 readonly Direct3D11CaptureFramePool pool;
 readonly GraphicsCaptureSession session;
 readonly GraphicsCaptureItem item;
 readonly nint hwnd;
 public Capture(nint h){
    hwnd=h;
    Require(GraphicsCaptureSession.IsSupported(),"Graphics Capture unavailable");
    item=Item(h);
    device=MakeDevice();
    pool=Direct3D11CaptureFramePool.CreateFreeThreaded(device,DirectXPixelFormat.B8G8R8A8UIntNormalized,2,item.Size);
    session=pool.CreateCaptureSession(item);
    session.IsCursorCaptureEnabled=false;
    session.StartCapture();
 }
 public BitmapSource Read(Rect view)=>ReadOptional(view,4000)??throw new Exception("No frame received");
 public BitmapSource? ReadOptional(Rect view,int timeout){
    using var frame=Next(timeout);
    if(frame==null)return null;
    using var b=SoftwareBitmap.CreateCopyFromSurfaceAsync(frame.Surface).AsTask().WaitAsync(TimeSpan.FromSeconds(4)).GetAwaiter().GetResult();
    int w=b.PixelWidth,h=b.PixelHeight;
    GetWindowRect(hwnd,out var outer);
    var bounds=outer.Bounds;
    Require(w==frame.ContentSize.Width&&h==frame.ContentSize.Height,"Window resized, observe again");
    var pixels=new byte[w*h*4];b.CopyToBuffer(pixels.AsBuffer());
    var img=BitmapSource.Create(w,h,96,96,PixelFormats.Bgr32,null,pixels,w*4);
    // WGC may exclude invisible resize borders. Align the crop with the DWM frame.
    if(DwmGetWindowAttribute(hwnd,9,out var dwm,16)==0&&dwm.R-dwm.L==w&&dwm.B-dwm.T==h)bounds=dwm.Bounds;
    var crop=new Int32Rect((int)(view.X-bounds.X),(int)(view.Y-bounds.Y),(int)view.Width,(int)view.Height);
    Require(crop.X>=0&&crop.Y>=0&&crop.X+crop.Width<=w&&crop.Y+crop.Height<=h,"Document outside capture bounds");
    var result=new CroppedBitmap(img,crop);result.Freeze();return result;
 }
 [DllImport("dwmapi")] static extern int DwmGetWindowAttribute(nint h,int attr,out Box rect,int bytes);
 Direct3D11CaptureFrame? Next(int timeout){
    long end=Environment.TickCount64+timeout;
    while(Environment.TickCount64<end){
       var frame=pool.TryGetNextFrame();
       if(frame!=null)return frame;
       Thread.Sleep(12);
    }
    return null;
 }
 public static byte[] Encode(BitmapSource source,int width){
    if(width>0&&width<source.PixelWidth){double s=(double)width/source.PixelWidth;source=new TransformedBitmap(source,new ScaleTransform(s,s));}
    BitmapEncoder enc=new PngBitmapEncoder();enc.Frames.Add(BitmapFrame.Create(source));
    using var ms=new MemoryStream();enc.Save(ms);return ms.ToArray();
 }
 public void Dispose(){session.Dispose();pool.Dispose();device.Dispose();}
}

