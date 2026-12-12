import React from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import Card from "./Card";

const now = Date.parse("2099-01-01T12:00:00Z");
const event = {
  id: 7,
  name: "After Hours",
  venue: "The Piano Man",
  category: "Music",
  starts: "2099-01-02T14:00:00Z",
  price: 650,
  seats: 3,
};
const button = (name) => screen.getByRole("button", { name });

afterEach(cleanup);

describe("event card", () => {
  it("lets a buyer book an upcoming event with seats left", () => {
    const open = vi.fn();
    render(<Card item={event} now={now} open={open} />);
    expect(screen.getByText("3 left")).toBeTruthy();
    button("Book").click();
    expect(open).toHaveBeenCalledWith("Book", event);
  });

  it("disables booking when the event is sold out", () => {
    render(<Card item={{ ...event, seats: 0 }} now={now} open={vi.fn()} />);
    expect(button("Sold out").disabled).toBe(true);
  });

  it("disables booking once the event has started", () => {
    const started = { ...event, starts: "2099-01-01T11:59:00Z" };
    render(<Card item={started} now={now} open={vi.fn()} />);
    expect(button("Started").disabled).toBe(true);
  });

  it("shows organiser actions only to admins", () => {
    const { rerender } = render(<Card item={event} now={now} open={vi.fn()} />);
    expect(screen.queryByRole("button", { name: "Edit" })).toBeNull();
    rerender(<Card item={event} now={now} open={vi.fn()} admin />);
    for (const name of ["Edit", "Add seats", "Delete"]) button(name);
  });
});

describe("booking card", () => {
  const booking = {
    id: 3,
    tickets: 2,
    total: 1300,
    status: "confirmed",
    event,
  };

  it("offers cancellation before the event starts", () => {
    const open = vi.fn();
    render(<Card item={booking} now={now} open={open} />);
    expect(screen.getByText(/2 tickets/)).toBeTruthy();
    button("Cancel booking").click();
    expect(open).toHaveBeenCalledWith("Cancel booking", booking);
  });

  it("hides cancellation for cancelled or finished bookings", () => {
    const { rerender } = render(
      <Card item={{ ...booking, status: "cancelled" }} now={now} />,
    );
    expect(screen.getByText("Cancelled")).toBeTruthy();
    rerender(<Card item={booking} now={Date.parse("2100-01-01")} />);
    expect(screen.getByText("Ended")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Cancel booking" })).toBeNull();
  });
});
