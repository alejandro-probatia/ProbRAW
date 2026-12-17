// Small C ABI over the same OpenCV operations used by the reference.
// Ownership of every input/output buffer stays with the Rust caller.
#include <opencv2/imgproc.hpp>
#include <opencv2/imgcodecs.hpp>
#include <opencv2/calib3d.hpp>
#include <cmath>
#include <algorithm>
#include <array>
#include <vector>

using namespace cv;
using Contours = std::vector<std::vector<Point>>;

// Process-wide startup only. The caller has not started parallel work.
extern "C" int pr_set_threads(int count) noexcept {
    try {
        cv::setNumThreads(count);
        return cv::getNumThreads();
    } catch (...) { return 0; }
}

// Use OpenCV for the same projective interpolation and integer colour
// conversion as the reference. The estimator and patch ordering live in Rust.
extern "C" int pr_board_channels(unsigned char *bgr,int w,int h,const double *matrix,
                                  unsigned char *channels) noexcept {
    try {
        Mat src(h,w,CV_8UC3,bgr), transform(3,3,CV_64F,const_cast<double *>(matrix));
        Mat board,hsv,gray,output(400,600,CV_8UC2,channels);
        warpPerspective(src,board,transform,Size(600,400),INTER_LINEAR);
        cvtColor(board,hsv,COLOR_BGR2HSV);
        cvtColor(board,gray,COLOR_BGR2GRAY);
        const Mat planes[]={hsv,gray};
        const int mapping[]={1,0,3,1};
        mixChannels(planes,2,&output,1,mapping,2);
        return 1;
    } catch(...) {return 0;}
}

extern "C" int pr_candidates(unsigned char* bgr, int w, int h, int* boxes, int capacity) noexcept {
    try {
        Mat im(h,w,CV_8UC3,bgr), gray,hsv,sat;
        cvtColor(im, gray, COLOR_BGR2GRAY);
        cvtColor(im, hsv, COLOR_BGR2HSV);
        extractChannel(hsv,sat,1);
        hsv.release();
        Mat mask=((gray>45)&(sat>20))|((gray>50)&(gray<240)&(sat<=24));
        morphologyEx(mask,mask,MORPH_OPEN,Mat::ones(5,5,CV_8U));
        morphologyEx(mask,mask,MORPH_CLOSE,Mat::ones(9,9,CV_8U));
        Contours contours;
        findContours(mask, contours, RETR_EXTERNAL, CHAIN_APPROX_SIMPLE);
        int count=0;
        for(const auto &c:contours) {
            const auto r=boundingRect(c);
            const double side=(r.width+r.height)*0.5;
            if(side<std::max(12.0,std::min(h,w)*0.013)||side>std::min(h,w)*0.13) continue;
            if(std::max(r.width,r.height)>1.65*std::min(r.width,r.height)||
               contourArea(c)<0.35*double(r.width)*r.height) continue;
            if(count==capacity) return -1;
            boxes[4*count]=r.x; boxes[4*count+1]=r.y;
            boxes[4*count+2]=r.width; boxes[4*count+3]=r.height;
            ++count;
        }
        return count;
    } catch(...) {return -1;}
}

extern "C" int pr_fit(const float *src, const float *dst, int n, double *homography, float *errors) noexcept {
    try {
        std::vector<Point2f> a,b,out;
        for(int i=0;i<n;++i) {
            a.emplace_back(src[2*i],src[2*i+1]);
            b.emplace_back(dst[2*i],dst[2*i+1]);
        }
        Mat mask;
        Mat H=findHomography(a,b,RANSAC,22.0,mask);
        if(H.empty()||mask.empty()) return 0;
        perspectiveTransform(a,out,H);
        std::copy_n(H.ptr<double>(),9,homography);
        int count=0;
        for(int i=0;i<n;++i) if(mask.at<uchar>(i)) {
            Point2f d=out[i]-b[i];
            errors[count++]=std::sqrt(d.dot(d));
        }
        return count;
    } catch(...) {return -1;}
}

extern "C" int pr_quad(unsigned char *bgr,int w,int h,float *corners,double *geometry) noexcept {
    try {
        Mat gray,edges;
        cvtColor(Mat(h,w,CV_8UC3,bgr),gray,COLOR_BGR2GRAY);
        GaussianBlur(gray,gray,Size(5,5),0);
        Canny(gray,edges,40,130);
        dilate(edges,edges,Mat::ones(3,3,CV_8U));
        Contours contours;
        findContours(edges,contours,RETR_LIST,CHAIN_APPROX_SIMPLE);
        double best=-1e9;
        for(const auto& c:contours) {
            std::vector<Point> p;
            approxPolyDP(c,p,0.02*arcLength(c,true),true);
            if(p.size()!=4||!isContourConvex(p)) continue;
            double area=contourArea(p)/(double(w)*h);
            if(area<0.02) continue;
            auto size=minAreaRect(p).size;
            if(std::min(size.width,size.height)<=0) continue;
            double ratio=double(std::max(size.width,size.height))/std::min(size.width,size.height);
            double score=area-0.2*std::abs(ratio-1.5);
            if(score<=best) continue;
            best=score;
            for(int i=0;i<4;++i) {corners[2*i]=float(p[i].x); corners[2*i+1]=float(p[i].y);}
            geometry[0]=area;
            geometry[1]=ratio;
        }
        return best==-1e9 ? 0 : 1;
    } catch(...) {return -1;}
}

extern "C" int pr_overlay(unsigned char *bgr,int w,int h,const int* points,int count,
                           void *dest, void (*store)(void*,const unsigned char*,size_t)) noexcept {
    try {
        Mat buffer(h,w,CV_8UC3,bgr);
        for(int i=0;i<count;++i){
            std::vector<Point> poly;
            for(int j=0;j<4;++j) {
                poly.emplace_back(*points, *(points+1));
                points+=2;
            }
            polylines(buffer,poly,true,i==0?Scalar(0,255,0):Scalar(0,128,255),i==0?2:1);
        }
        std::vector<uchar> png;
        if(!imencode(".png",buffer,png)) return 0;
        store(dest,png.data(),png.size());
        return 1;
    } catch(...) {return 0;}
}

extern "C" int pr_median(float *pixels,int w,int h) noexcept {
    try {
        cv::Mat plane(h,w,CV_32FC1,pixels);
        cv::medianBlur(plane,plane,3);
        return 1;
    } catch (...) {return 0;}
}
