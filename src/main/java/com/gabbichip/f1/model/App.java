package com.gabbichip.f1.model;

public class App {
    private int id;
    private String name;
    private String url;
    private int checkIntervalSec;
    private boolean active;

    public App() {}

    public App(int id, String name, String url, int checkIntervalSec, boolean active) {
        this.id = id;
        this.name = name;
        this.url = url;
        this.checkIntervalSec = checkIntervalSec;
        this.active = active;
    }

    public int getId() { return id; }
    public void setId(int id) { this.id = id; }
    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getUrl() { return url; }
    public void setUrl(String url) { this.url = url; }
    public int getCheckIntervalSec() { return checkIntervalSec; }
    public void setCheckIntervalSec(int checkIntervalSec) { this.checkIntervalSec = checkIntervalSec; }
    public boolean isActive() { return active; }
    public void setActive(boolean active) { this.active = active; }
}