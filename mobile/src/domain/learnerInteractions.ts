import type { Course } from "./contracts";

export function filterCourses(courses: Course[], category: string): Course[] {
  return category === "All" ? courses : courses.filter(course => course.id.startsWith(category.toLowerCase() + "_"));
}

export function optionAnswerKey(index: number): string {
  if (!Number.isInteger(index) || index < 0 || index > 3) throw new RangeError("Invalid option index");
  return "ABCD"[index];
}
