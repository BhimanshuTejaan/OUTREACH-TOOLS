CREATE TABLE IF NOT EXISTS `local_jobs` (
	`id` text PRIMARY KEY NOT NULL,
	`reel_url` text NOT NULL,
	`status` text NOT NULL,
	`transcript` text,
	`error` text,
	`created_at` integer NOT NULL,
	`updated_at` integer NOT NULL
);
