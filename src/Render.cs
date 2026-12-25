using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using static Native;
sealed class AppImage:IDisposable{
 [DllImport("user32.dll")] static extern bool PrintWindow(nint h,nint dc,uint flags);
 [DllImport("gdi32.dll")] static extern nint CreateCompatibleDC(nint dc);
 [DllImport("gdi32.dll")] static extern nint CreateDIBSection(nint dc,ref Header info,uint usage,out nint ptr,nint section,uint offset);
 [DllImport("gdi32.dll")] static extern nint SelectObject(nint dc,nint obj);
 [DllImport("gdi32.dll")] static extern bool DeleteObject(nint obj);
 [DllImport("gdi32.dll")] static extern bool DeleteDC(nint dc);
 [StructLayout(LayoutKind.Sequential)]struct Header{
   public int size,width,height;public short planes,bits;public int compression,bytes,xp,yp,palette,important;
 }
 readonly nint hwnd;
 public AppImage(nint h){hwnd=h;}
 public BitmapSource Read(Rect area){
   Require(GetWindowRect(hwnd,out var r),"Window unavailable");
   int w=r.R-r.L,h=r.B-r.T;
   Require(w>0&&h>0&&(long)w*h<=32000000,"Size invalid");
   var header=new Header{size=40,width=w,height=-h,planes=1,bits=32};
   var dc=CreateCompatibleDC(0);
   Require(dc!=0,"No drawing context");
   nint bmp=0,old=0;
   try{
     bmp=CreateDIBSection(dc,ref header,0,out var ptr,0,0);
     Require(bmp!=0&&ptr!=0,"No buffer");
     old=SelectObject(dc,bmp);Require(old!=0&&old!=-1,"No target");
     Require(PrintWindow(hwnd,dc,2),"App did not render");
     Require(GetWindowRect(hwnd,out var after)&&r.Bounds==after.Bounds,"Changed during render");
     var src=BitmapSource.Create(w,h,96,96,PixelFormats.Bgr32,null,ptr,w*h*4,w*4);
     var crop=new CroppedBitmap(src,new Int32Rect((int)area.X-r.L,(int)area.Y-r.T,(int)area.Width,(int)area.Height));crop.Freeze();
     return crop;
   }finally{if(old!=0&&old!=-1)SelectObject(dc,old);if(bmp!=0)DeleteObject(bmp);DeleteDC(dc);}
 }
 public void Dispose(){}
}
partial class Program{
 static BitmapSource RenderDesktop(nint handle,Rect area){
    if(!args.ContainsKey("render")||B("render")){
       using var src=new AppImage(handle);
       return src.Read(area);
    }
    using var cap=new Capture(handle);
    return cap.Read(area);
 }
}

